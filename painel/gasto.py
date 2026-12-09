"""Gasto em tokens de cada agente acionado pelo painel, por pedido e por tarefa.
Fica em painel/dados/gasto.jsonl (fora do Git, só neste computador), que só cresce: uma linha quando o agente
começa e outra quando termina. Nada é lido daqui para decidir ou retomar, e falha ao registrar nunca para um pedido.
Gasto que não deu para medir aparece como "não medido", nunca como zero."""
import json, re, secrets, threading, time

import estado, passos, preco

TIPOS = ("entrada", "saida", "cache_escrita", "cache_leitura")
SEM_TAREFA = "sem tarefa"
NAO_MEDIDO = "não medido"
# Como o Claude chama cada tipo: nas mensagens e no total por modelo.
DA_MENSAGEM = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
DO_MODELO = ("inputTokens", "outputTokens", "cacheCreationInputTokens", "cacheReadInputTokens")

trava = threading.Lock()


def arquivo():
    return estado.DADOS / "gasto.jsonl"


def anotar(registro):
    try:
        with trava:
            arquivo().parent.mkdir(exist_ok=True)
            with open(arquivo(), "a") as f:
                # Começa em linha nova: uma escrita cortada antes não estraga esta.
                f.write("\n" + json.dumps(registro, ensure_ascii=False) + "\n")
    except Exception:
        pass


def contagem(dados, nomes):
    """{tipo: tokens} do que o Claude informou; vazio se não informou nada."""
    saida = {tipo: int(dados.get(nome) or 0) for tipo, nome in zip(TIPOS, nomes)}
    return saida if any(saida.values()) else {}


def somar(destino, modelos):
    """Soma {modelo: {tipo: tokens}} em destino."""
    for modelo, valores in modelos.items():
        alvo = destino.setdefault(modelo, dict.fromkeys(TIPOS, 0))
        for tipo in TIPOS:
            alvo[tipo] += valores.get(tipo, 0)
    return destino


def sem_variante(modelo):
    """"modelo[1m]" é o mesmo modelo das mensagens."""
    return str(modelo).split("[")[0]


class Medidor:
    """Acompanha um acionamento de agente. Sem pedido (começado antes de existir o registro), não faz nada."""

    def __init__(self, pedido, titulo, agente, tarefa=None):
        self.base = pedido and {"acionamento": secrets.token_hex(8), "pedido": pedido,
                                "titulo": str(titulo)[:200], "agente": agente}
        self.agente, self.tarefa = agente, tarefa
        self.mensagens = {}  # id: modelo, tokens e a tarefa em que a mensagem começou
        self.ultima = {}     # a mensagem em curso de cada conversa
        self.comandos = {}   # uso de ferramenta que abre ou fecha tarefa, esperando o resultado
        self.resultado = None
        self.falhou = False  # algo não foi entendido: o que se sabe é só uma parte
        self.sessoes = set() # para o registro do terminal (consumo.py) não contar de novo
        self.passos = passos.Passos()  # o que ocupou a conversa
        if self.base:
            anotar({**self.base, "inicio": time.time()})

    def ler(self, linha):
        """Uma linha (ou o objeto já lido) do que o Claude escreveu."""
        if not self.base:
            return
        try:
            if isinstance(linha, str):
                try:
                    linha = json.loads(linha)
                except ValueError:
                    return
            self.passos.ler(linha)  # tem a própria proteção: não afeta a conta do gasto
            self.entender(linha)
        except Exception:
            self.falhou = True

    def custo_agora(self):
        """US$ de tabela do que esta sessão já usou (mensagem sem preço não conta)."""
        return sum(preco.custo(r["modelo"], r["tokens"], agente=True) or 0.0 for r in self.mensagens.values())

    def entender(self, m):
        tipo, conversa = m.get("type"), m.get("parent_tool_use_id")
        if m.get("session_id"):
            self.sessoes.add(str(m["session_id"]))
        if tipo == "result":
            self.resultado = m
        elif tipo == "stream_event":
            evento = m["event"]
            if evento.get("type") == "message_start":
                self.ultima[conversa] = self.mensagem(evento["message"])
            elif evento.get("type") == "message_delta" and conversa in self.ultima:
                # O total de saída da mensagem só vem aqui.
                novos = contagem(evento.get("usage") or {}, DA_MENSAGEM)
                tokens = self.ultima[conversa]["tokens"]
                for chave, valor in novos.items():
                    tokens[chave] = max(tokens.get(chave, 0), valor)
        elif tipo == "assistant":
            self.mensagem(m["message"])
            for bloco in m["message"].get("content") or []:
                if bloco.get("type") == "tool_use" and bloco.get("name") == "Bash":
                    achados = re.findall(
                        r"(?:^|[;&|\n])\s*python3?\s+\S*estado\.py\s+(iniciar|concluir)\s+" + self.agente +
                        r"\s+(\d+)", str(bloco["input"].get("command", "")))
                    if achados:
                        self.comandos[bloco["id"]] = achados
        elif tipo == "user":
            blocos = m["message"].get("content")
            for bloco in blocos if isinstance(blocos, list) else []:
                if bloco.get("type") == "tool_result":
                    achados = self.comandos.pop(bloco.get("tool_use_id"), [])
                    if not bloco.get("is_error"):
                        for acao, numero in achados:
                            self.trocar(acao, int(numero))

    def mensagem(self, dados):
        """A mesma mensagem chega mais de uma vez: conta só uma."""
        registro = self.mensagens.get(dados["id"])
        if not registro:
            registro = self.mensagens[dados["id"]] = {
                "modelo": sem_variante(dados.get("model") or "desconhecido"), "tarefa": self.tarefa,
                "tokens": contagem(dados.get("usage") or {}, DA_MENSAGEM)}
        return registro

    def trocar(self, acao, numero):
        nome = nome_da_tarefa(self.agente, numero)
        if acao == "iniciar":
            self.tarefa = nome
        elif self.tarefa == nome:
            self.tarefa = None

    def total_informado(self):
        """O total da sessão, que o Claude só informa no fim."""
        r = self.resultado or {}
        total = {}
        for modelo, dados in (r.get("modelUsage") or {}).items():
            valores = contagem(dados, DO_MODELO)
            if valores:
                somar(total, {sem_variante(modelo): valores})
        if not total:
            valores = contagem(r.get("usage") or {}, DA_MENSAGEM)
            modelos = {x["modelo"] for x in self.mensagens.values()}
            if valores:
                total = {modelos.pop() if len(modelos) == 1 else "desconhecido": valores}
        return total

    def custo_informado(self):
        """US$ de tabela que o próprio Claude informa no fim; None se não informou. Zero não é medida."""
        valor = (self.resultado or {}).get("total_cost_usd")
        if isinstance(valor, (int, float)) and not isinstance(valor, bool) and 0 < valor < float("inf"):
            return valor
        return None

    def medida(self):
        """(total, [(tarefa, modelos)], completo). As partes sempre somam o total."""
        vistas = {}
        for x in self.mensagens.values():
            if x["tokens"]:
                somar(vistas.setdefault(x["tarefa"], {}), {x["modelo"]: x["tokens"]})
        total = self.total_informado()
        completo = bool(total) and not self.falhou
        if not total:  # parou no meio: vale o que chegou até ali
            for modelos in vistas.values():
                somar(total, modelos)
        resta = {modelo: dict(valores) for modelo, valores in total.items()}
        partes = {}
        for tarefa, modelos in vistas.items():
            if tarefa is None:
                continue
            for modelo, valores in modelos.items():
                # Nunca passa do total: sem contar nada em dobro.
                cabe = {t: min(valores.get(t, 0), resta.get(modelo, {}).get(t, 0)) for t in TIPOS}
                if any(cabe.values()):
                    somar(partes.setdefault(tarefa, {}), {modelo: cabe})
                    for t in TIPOS:
                        resta[modelo][t] -= cabe[t]
        fora = {modelo: valores for modelo, valores in resta.items() if any(valores.values())}
        if fora:
            partes[None] = fora
        return total, list(partes.items()), completo

    def terminar(self):
        if not self.base:
            return
        try:
            total, partes, completo = self.medida()
        except Exception:
            total, partes, completo = {}, [], False
        try:
            vistos = self.passos.lista(self.mensagens)
            parcial = self.falhou or self.passos.falhou or not self.resultado
        except Exception:
            vistos, parcial = None, True
        anotar({**self.base, "fim": time.time(), "completo": completo, "total": total,
                "custo": self.custo_informado(),
                "passos": vistos, "passos_incompletos": parcial,
                "sessoes": sorted(self.sessoes),
                "tarefas": [{"tarefa": tarefa, "modelos": modelos} for tarefa, modelos in partes]})
        self.base = None  # terminar de novo não repete


def nome_da_tarefa(agente, numero):
    try:
        return json.loads(estado.ARQUIVO.read_text())["agentes"][agente]["tarefas"][numero - 1]["nome"]
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return f"tarefa {numero}"


def ligar_entrega(pedido, pr):
    """Diz qual PR levou o que se gastou no pedido. Linha sem acionamento: não conta como gasto."""
    numero = str(pr).rsplit("/", 1)[-1]
    if pedido and numero.isdigit():
        anotar({"pedido": pedido, "entrega": int(numero)})


def entregas():
    """{número da PR: {pedidos}} do que o painel ligou."""
    saida = {}
    try:
        linhas = arquivo().read_text(errors="replace").splitlines()
    except FileNotFoundError:
        return saida
    for linha in linhas:
        try:
            d = json.loads(linha)
            saida.setdefault(int(d["entrega"]), set()).add(str(d["pedido"]))
        except (ValueError, KeyError, TypeError):
            continue
    return saida


def acionamentos():
    """Um por acionamento: a linha do fim substitui a do começo."""
    saida = {}
    try:
        linhas = arquivo().read_text(errors="replace").splitlines()
    except FileNotFoundError:
        return []
    for linha in linhas:
        try:
            d = json.loads(linha)
            if "fim" in d or d["acionamento"] not in saida:
                # O começo continua: é dele a data do acionamento.
                saida[d["acionamento"]] = {**saida.get(d["acionamento"], {}), **d}
        except (ValueError, KeyError, TypeError):
            continue
    return list(saida.values())


def vazio():
    return {"acionamentos": 0, "nao_medidos": 0, "incompletos": 0, "total": {}, "tarefas": {}}


def por_pedido():
    """{pedido: {titulo, total, agentes: {agente: {total, tarefas, acionamentos, nao_medidos, incompletos}}}}.
    total e cada tarefa são {modelo: {tipo: tokens}}; quando nada pôde ser medido, total é "não medido".
    incompletos: pararam no meio, então o número deles é só o que se viu até ali."""
    pedidos = {}
    for a in acionamentos():
        p = pedidos.setdefault(a["pedido"], {"titulo": a["titulo"], "total": {}, "agentes": {}})
        ag = p["agentes"].setdefault(a["agente"], vazio())
        ag["acionamentos"] += 1
        if not a.get("total"):
            ag["nao_medidos"] += 1
            continue
        ag["incompletos"] += not a["completo"]
        somar(ag["total"], a["total"])
        somar(p["total"], a["total"])
        for parte in a["tarefas"]:
            somar(ag["tarefas"].setdefault(parte["tarefa"] or SEM_TAREFA, {}), parte["modelos"])
    for p in pedidos.values():
        for dono in (p, *p["agentes"].values()):
            dono["total"] = dono["total"] or NAO_MEDIDO
    return pedidos

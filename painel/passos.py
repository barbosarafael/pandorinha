"""O que ocupou a conversa de cada agente acionado pelo painel: passos, ferramentas e tamanho das respostas.
Guarda só números, nomes de ferramentas e de arquivos do projeto, nunca textos, comandos ou buscas.
Vai junto do gasto (gasto.py). O que não deu para medir fica vazio (None), nunca zero."""
import estado

FERRAMENTAS = ("Read", "Glob", "Grep", "Edit", "Write", "MultiEdit", "NotebookEdit", "Bash", "WebFetch", "WebSearch")
OUTRA = "outra"
OUTRO_ARQUIVO = "outro arquivo"
ACOES = {"Read": "Ler", "Glob": "Buscar", "Grep": "Buscar", "Edit": "Editar", "Write": "Editar",
         "MultiEdit": "Editar", "NotebookEdit": "Editar", "Bash": "Rodar comando"}
MAIORES = 5


def do_projeto(caminho):
    """O nome do arquivo dentro do projeto; qualquer outra coisa não é guardada."""
    try:
        raiz = estado.RAIZ.resolve()
        alvo = (raiz / caminho).resolve()
        if not alvo.is_file():
            return OUTRO_ARQUIVO
        nome = alvo.relative_to(raiz).as_posix()
        nome.encode()  # um nome que não dá para gravar não pode estragar o registro do gasto
        return nome
    except (OSError, ValueError, TypeError, RuntimeError):
        return OUTRO_ARQUIVO


def tamanho(conteudo):
    """Caracteres devolvidos; None se não veio ou tem algo que não é texto (uma imagem, por exemplo)."""
    if isinstance(conteudo, str):
        return len(conteudo)
    if isinstance(conteudo, list) and all(isinstance(b, dict) and b.get("type") == "text" for b in conteudo):
        return sum(len(b["text"]) for b in conteudo)
    return None


class Passos:
    """Um passo é uma resposta do modelo na conversa do agente."""

    def __init__(self):
        self.passos = {}  # id da mensagem: {uso de ferramenta: o que se sabe dele}
        self.usos = {}
        self.falhou = False

    def ler(self, m):
        try:
            self.entender(m)
        except Exception:
            self.falhou = True

    def entender(self, m):
        if m.get("parent_tool_use_id"):
            return  # outra conversa: não ocupa a do agente
        tipo = m.get("type")
        if tipo == "stream_event" and m["event"].get("type") == "message_start":
            self.passos.setdefault(m["event"]["message"]["id"], {})
        elif tipo == "assistant":
            mensagem = m["message"]
            if mensagem.get("model") == "<synthetic>":
                return  # aviso local, sem chamada ao modelo
            passo = self.passos.setdefault(mensagem["id"], {})
            for b in mensagem.get("content") or []:
                if b.get("type") == "tool_use":
                    nome = b.get("name")
                    uso = {"ferramenta": nome if nome in FERRAMENTAS else OUTRA, "caracteres": None}
                    if nome == "Read":
                        entrada = b.get("input") or {}
                        uso["arquivo"] = do_projeto(entrada.get("file_path"))
                        uso["inteiro"] = all(entrada.get(x) is None for x in ("offset", "limit", "pages"))
                    passo[b["id"]] = self.usos[b["id"]] = uso
        elif tipo == "user":
            blocos = m["message"].get("content")
            for b in blocos if isinstance(blocos, list) else []:
                uso = b.get("type") == "tool_result" and self.usos.get(b.get("tool_use_id"))
                if not uso:
                    continue
                uso["caracteres"] = tamanho(b.get("content"))
                # Sem pedir trecho, um arquivo grande também vem pela metade.
                extra = m.get("tool_use_result")
                lido = extra.get("file") if isinstance(extra, dict) else None
                if uso["ferramenta"] == "Read" and isinstance(lido, dict):
                    vieram, total = lido.get("numLines"), lido.get("totalLines")
                    if isinstance(vieram, int) and isinstance(total, int) and vieram < total:
                        uso["inteiro"] = False

    def lista(self, mensagens):
        """[{conversa: tokens, ferramentas}] para guardar, ou None se nada foi visto.
        mensagens é o que o medidor do gasto sabe de cada uma."""
        saida = []
        for ident, usos in self.passos.items():
            tokens = (mensagens.get(ident) or {}).get("tokens") or {}
            conversa = sum(tokens.get(t, 0) for t in ("entrada", "cache_escrita", "cache_leitura"))
            saida.append({"conversa": conversa or None, "ferramentas": list(usos.values())})
        return saida or None


def juntar(itens, uso):
    """Um item junta o mesmo arquivo lido do mesmo jeito, ou o mesmo tipo de ação nos demais casos."""
    acao = ACOES.get(uso["ferramenta"], "Outra ferramenta")
    arquivo, inteiro = uso.get("arquivo"), uso.get("inteiro")
    item = itens.setdefault((acao, arquivo, inteiro), {
        "acao": acao, "arquivo": arquivo, "inteiro": inteiro, "vezes": 0, "caracteres": None, "sem_tamanho": 0})
    item["vezes"] += 1
    if uso["caracteres"] is None:
        item["sem_tamanho"] += 1
    else:
        item["caracteres"] = (item["caracteres"] or 0) + uso["caracteres"]


def resumo(acionamentos):
    """Os acionamentos de um agente num pedido, cada um como (passos ou None, incompleto)."""
    quantos, conversas, itens, sem, incompleto = 0, [], {}, 0, False
    for passos, parcial in acionamentos:
        try:
            if not passos:
                raise ValueError
            deste, tamanhos = {}, []
            for passo in passos:
                if passo["conversa"] is not None:
                    tamanhos.append(int(passo["conversa"]))
                for uso in passo["ferramentas"]:
                    juntar(deste, uso)
        except (ValueError, KeyError, TypeError, AttributeError):
            sem += 1
            continue
        quantos += len(passos)
        conversas += tamanhos
        incompleto = incompleto or bool(parcial)
        for chave, item in deste.items():
            antes = itens.get(chave)
            if antes:
                item["vezes"] += antes["vezes"]
                item["sem_tamanho"] += antes["sem_tamanho"]
                if antes["caracteres"] is not None:
                    item["caracteres"] = antes["caracteres"] + (item["caracteres"] or 0)
            itens[chave] = item
    # Do que mais ocupou ao que menos; sem tamanho medido, no fim.
    ordem = sorted(itens.values(), key=lambda x: (x["caracteres"] is None, -(x["caracteres"] or 0), -x["vezes"]))
    return {"passos": quantos or None, "menor": min(conversas, default=None), "maior": max(conversas, default=None),
            "itens": ordem[:MAIORES], "nao_medidos": sem, "incompleto": incompleto}

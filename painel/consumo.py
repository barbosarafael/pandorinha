#!/usr/bin/env python3
"""Consumo fora do painel, em tokens e US$ de tabela: conversas no terminal, coordenação do /build e os agentes.
Roda sozinho pelos hooks, lendo o histórico que o Claude Code guarda neste computador, e copia só números,
data e origem (nunca o texto das conversas) para painel/dados/consumo.jsonl, que só cresce: o que já foi
registrado continua mesmo que a conversa original seja apagada. Cada mensagem conta uma vez só.
O gasto dos pedidos do painel fica em gasto.jsonl (gasto.py) e não se repete aqui.
O que não deu para medir fica sem tokens ("não medido"), nunca zero. Falhar aqui não atrapalha nada.
Cada conversa no terminal é conferida com o valor que o Claude Code entrega ao rodapé (rodape.py), o mesmo
do /usage. Só o que bateu deixa de ser "estimado, não conferido"."""
import fcntl, json, os, re, subprocess, sys, time
from datetime import datetime
from pathlib import Path

import estado, gasto, ideias, orcamento, passos, preco

CONVERSA = "conversa no terminal"
COORDENACAO = "coordenação do /build"
AGENTE_DO_BUILD = "agente do /build"
AGENTE_AVULSO = "agente fora do /build"
SEM_PEDIDO = "sem pedido"
NAO_IDENTIFICADO = "pedido não identificado"
BATEU, NAO_BATEU, NAO_CONFERIDO = "bateu", "não bateu", "não conferido"
TOLERANCIA = 0.02
# Só numa conversa aberta do zero é certo que o contador do /usage cobre exatamente ela.
COMECOS = {"startup": "", "resume": "conversa retomada: o /usage pode não cobrir ela inteira", "clear": "",  # o /clear zera o contador (visto no 2.1.340)
           "fork": "conversa copiada de outra: o /usage pode não cobrir ela inteira"}
SEM_COMECO = "não vi o começo desta conversa"
FIM_DO_BUILD = re.compile(r"estado\.py\s+aguardar\s+[\"'](revisar e )?(?i:fazer o merge)")


def arquivo():
    return estado.DADOS / "consumo.jsonl"


def arquivo_lidos():
    """Tamanho e data de cada conversa já lida, para não reler o que não mudou."""
    return estado.DADOS / "consumo-lidos.json"


def historico():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"


def apelido(caminho):
    """Como o Claude Code nomeia a pasta de histórico de um projeto."""
    return re.sub(r"[^A-Za-z0-9]", "-", str(caminho))


def pode_ser_daqui(nome):
    """Filtro pelo nome: o histórico de outros projetos nem é aberto."""
    raiz = apelido(estado.RAIZ)
    return nome == raiz or nome.startswith(raiz + "-") or bool(re.search(r"(^|-)pandorinha(-|$)", nome, re.I))


def pasta_do_projeto(cwd):
    """"atual", "antiga" ou None (outro projeto)."""
    caminho = Path(cwd)
    if caminho == estado.RAIZ or estado.RAIZ in caminho.parents:
        return "atual"
    partes = [x.lower() for x in caminho.parts]
    rascunho = len(partes) > 2 and partes[1] == "tmp" and partes[2].startswith("claude-") and any(
        re.search(r"-pandorinha(-|$)", x) for x in partes[3:])
    return "antiga" if "pandorinha" in partes or rascunho else None


def linhas(caminho):
    for linha in caminho.read_text(errors="replace").splitlines():
        try:
            d = json.loads(linha)
        except ValueError:
            continue
        if isinstance(d, dict):
            yield d


def texto_de(conteudo):
    if isinstance(conteudo, str):
        return conteudo
    return "\n".join(str(b.get("text", "")) for b in conteudo or [] if isinstance(b, dict) and b.get("type") == "text")


def fala_da_pessoa(d):
    """O que a pessoa escreveu; None para avisos e resultados que o próprio Claude Code insere."""
    if d.get("isMeta") or d.get("isCompactSummary") or d.get("isSidechain"):
        return None
    texto = texto_de(d["message"].get("content")).strip()
    origem = (d.get("origin") or {}).get("kind")
    if not texto or (origem and origem != "human"):
        return None
    if not origem and texto.startswith(("<", "[Request")) and "<command-name>" not in texto:
        return None
    return texto


class Sessao:
    """Uma conversa e os agentes dela."""

    def __init__(self, principal, agentes):
        self.principal, self.agentes = principal, agentes
        self.mensagens = {}    # id: registro
        self.acionados = {}    # uso de ferramenta que acionou um agente: dados do acionamento
        self.momentos = []     # (data, pedido) para agente sem ligação direta
        self.nomes = {}        # (pedido, agente, número): nome da tarefa
        self.cwd = None

    def ler(self, caminho, agente=None, pedido=None, acionamento=None):
        """Sem agente, é a conversa principal: o pedido muda no meio dela."""
        coordena = agente is None
        tarefa, encerrando, comandos = None, False, {}
        if agente == "seguranca" and pedido:
            tarefa = "Conferir o que mudou"  # a Segurança não registra tarefas
        for d in linhas(caminho):
            self.cwd = self.cwd or d.get("cwd")
            tipo, m = d.get("type"), d.get("message")
            if tipo == "user" and isinstance(m, dict):
                fala = fala_da_pessoa(d) if coordena else None
                if fala is not None:
                    if "<command-name>/build</command-name>" in fala:
                        pedido, encerrando, tarefa = f"build-{d.get('uuid')}", False, None
                    elif encerrando:
                        pedido, encerrando = None, False
                    if pedido and fala.lower().startswith("cancel"):
                        encerrando = True
                    self.momentos.append((d.get("timestamp") or "", pedido))
                for b in m.get("content") if isinstance(m.get("content"), list) else []:
                    if isinstance(b, dict) and b.get("type") == "tool_result":
                        achados = comandos.pop(b.get("tool_use_id"), None)
                        if b.get("is_error"):
                            if b.get("tool_use_id") in self.acionados:
                                del self.acionados[b["tool_use_id"]]  # nem chegou a rodar
                            continue
                        if not achados:
                            continue
                        for acao, quem, numero in achados:
                            if acao == "tarefas":
                                for n, nome in re.findall(r"^(\d+): (.+)$", texto_de(b.get("content")), re.M):
                                    self.nomes[pedido, quem, int(n)] = nome[:200]
                            elif quem == agente:
                                nome = self.nomes.get((pedido, quem, int(numero)), f"tarefa {numero}")
                                if acao == "iniciar":
                                    tarefa = nome
                                elif tarefa == nome:
                                    tarefa = None
            elif tipo == "assistant" and isinstance(m, dict):
                if coordena and not pedido and d.get("attributionSkill") == "build":
                    pedido = NAO_IDENTIFICADO
                self.mensagem(d, m, agente, pedido, tarefa, acionamento)
                for b in m.get("content") or []:
                    if not isinstance(b, dict) or b.get("type") != "tool_use":
                        continue
                    entrada = b.get("input") or {}
                    if b.get("name") in ("Agent", "Task"):
                        self.acionados[b.get("id")] = {
                            "pedido": pedido, "agente": str(entrada.get("subagent_type") or "agente"),
                            "data": d.get("timestamp") or "", "branch": d.get("gitBranch") or ""}
                    elif b.get("name") == "Bash":
                        comando = str(entrada.get("command", ""))
                        achados = re.findall(
                            r"(?:^|[;&|\n])\s*python3?\s+\S*estado\.py\s+(?:(tarefas)\s+(\w+)()|"
                            r"(?:(iniciar|concluir)\s+(\w+)\s+(\d+)))", comando)
                        if achados:
                            comandos[b.get("id")] = [x[:3] if x[0] else x[3:] for x in achados]
                        if coordena and pedido and FIM_DO_BUILD.search(comando):
                            encerrando = True

    def mensagem(self, d, m, agente, pedido, tarefa, acionamento):
        """A mesma mensagem ocupa várias linhas: conta uma, com o maior número visto de cada tipo."""
        ident = m.get("id") or d.get("uuid")
        uso = m.get("usage")
        tokens = gasto.contagem(uso if isinstance(uso, dict) else {}, gasto.DA_MENSAGEM)
        if not ident or (m.get("model") == "<synthetic>" and not tokens):
            return  # aviso local, sem chamada ao modelo
        r = self.mensagens.get(ident)
        if not r:
            if agente:
                origem = AGENTE_DO_BUILD if pedido else AGENTE_AVULSO
            else:
                origem = COORDENACAO if pedido else CONVERSA
            r = self.mensagens[ident] = {
                "id": ident, "data": d.get("timestamp") or "", "origem": origem, "pedido": pedido,
                "branch": d.get("gitBranch") or "", "agente": agente, "tarefa": tarefa,
                "acionamento": acionamento, "programa": d.get("entrypoint") or "",
                "sessao": d.get("sessionId") or self.principal.stem,
                "modelo": gasto.sem_variante(m.get("model") or "desconhecido"), "completo": False, "tokens": {}}
        cache = uso.get("cache_creation") if tokens else None
        if isinstance(cache, dict):
            tokens["cache_1h"] = int(cache.get("ephemeral_1h_input_tokens") or 0)
        for chave, valor in tokens.items():
            r["tokens"][chave] = max(r["tokens"].get(chave, 0), valor)
        if tokens and uso.get("speed") not in (None, "standard"):
            r["rapido"] = True  # outro preço, que não está na tabela
        r["completo"] = r["completo"] or bool(m.get("stop_reason"))

    def registros(self):
        if self.principal.is_file():
            self.ler(self.principal)
        metas = []
        for caminho in self.agentes:
            try:
                meta = json.loads(caminho.with_suffix(".meta.json").read_text())
            except (OSError, ValueError):
                meta = {}
            metas.append((meta.get("spawnDepth") or 1, str(caminho), caminho, meta))
        com_arquivo = set()
        for _, _, caminho, meta in sorted(metas, key=lambda x: x[:2]):
            uso = meta.get("toolUseId")
            dono = self.acionados.get(uso)
            if dono:
                pedido = dono["pedido"]
            elif self.principal.is_file():
                primeira = next((d["timestamp"] for d in linhas(caminho) if d.get("timestamp")), "")
                pedido = next((p for quando, p in reversed(self.momentos) if quando <= primeira), None)
            else:
                pedido = NAO_IDENTIFICADO  # a conversa que acionou já foi apagada
            nome = str(meta.get("agentType") or (dono or {}).get("agente") or "agente")
            com_arquivo.add(uso)
            self.ler(caminho, nome, pedido, uso)
        # Agente acionado sem histórico: marcado como não medido, nunca zero.
        for uso, a in self.acionados.items():
            if uso not in com_arquivo:
                self.mensagens[f"agente:{uso}"] = {
                    "id": f"agente:{uso}", "data": a["data"],
                    "origem": AGENTE_DO_BUILD if a["pedido"] else AGENTE_AVULSO, "pedido": a["pedido"],
                    "branch": a["branch"], "agente": a["agente"], "tarefa": None, "acionamento": uso,
                    "programa": "", "sessao": self.principal.stem, "modelo": "desconhecido",
                    "completo": False, "tokens": {}}
        onde = self.cwd and pasta_do_projeto(self.cwd)
        if not onde:
            return []
        return [{**r, "pasta": self.cwd, "antiga": onde == "antiga"} for r in self.mensagens.values()]


def sessoes():
    """(conversa principal, que pode já não existir; arquivos dos agentes)."""
    try:
        pastas = [p for p in historico().iterdir() if p.is_dir() and pode_ser_daqui(p.name)]
    except OSError:
        return
    for pasta in pastas:
        nomes = {p.stem for p in pasta.glob("*.jsonl")}
        nomes.update(p.parent.name for p in pasta.glob("*/subagents"))
        for nome in nomes:
            yield pasta / f"{nome}.jsonl", sorted((pasta / nome / "subagents").rglob("agent-*.jsonl"))


def marca(principal, agentes):
    saida = []
    for p in (principal, *agentes):
        if p.is_file():
            s = p.stat()
            saida.append([p.name, s.st_size, s.st_mtime_ns])
    return saida


def registrados():
    """{id: registro}; uma linha posterior substitui a anterior."""
    saida = {}
    if arquivo().exists():
        for d in linhas(arquivo()):
            if "id" in d:
                saida[d["id"]] = d
    return saida


def do_painel():
    """Sessões que o painel já mediu: não entram de novo."""
    return {s for a in gasto.acionamentos() for s in a.get("sessoes", [])}


def registrar():
    """Lê o que mudou no histórico. Repetir não muda o total."""
    estado.DADOS.mkdir(exist_ok=True)
    with open(estado.DADOS / ".trava-consumo", "w") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        ja = registrados()
        try:
            lidos = json.loads(arquivo_lidos().read_text()) if ja else {}
        except (OSError, ValueError):
            lidos = {}
        painel, novos, pendentes = do_painel(), [], []
        for principal, agentes in sessoes():
            try:
                agora = marca(principal, agentes)
                if lidos.get(str(principal)) != agora:
                    pendentes.append((principal, Sessao(principal, agentes).registros()))
                    lidos[str(principal)] = agora
            except Exception:
                continue  # uma conversa ilegível não impede as outras; é tentada de novo depois
        # A conversa original antes da cópia que a retomou: a mensagem fica com quem a fez primeiro.
        pendentes.sort(key=lambda x: (min((r["data"] for r in x[1]), default=""), str(x[0])))
        for _, registros in pendentes:
            for r in registros:
                if r["sessao"] in painel:
                    continue
                antes = ja.get(r["id"])
                if antes:  # de quem é não muda; só os números podem crescer
                    tokens = {t: max(antes["tokens"].get(t, 0), r["tokens"].get(t, 0))
                              for t in {*antes["tokens"], *r["tokens"]}}
                    r = {**antes, "tokens": tokens, "completo": antes["completo"] or r["completo"]}
                    if r == antes:
                        continue
                ja[r["id"]] = r
                novos.append(r)
        if novos:
            with open(arquivo(), "a") as f:
                # Começa em linha nova: uma escrita cortada antes não estraga esta.
                f.write("\n" + "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in novos))
        tmp = arquivo_lidos().with_suffix(".tmp")
        tmp.write_text(json.dumps(lidos))
        os.replace(tmp, arquivo_lidos())


def custo_de(r):
    """US$ de tabela de uma mensagem registrada, ou None."""
    if r.get("rapido"):
        return None
    return preco.custo(r.get("modelo"), r.get("tokens"), bool(r.get("agente")))


def arquivo_comecos():
    return estado.DADOS / "comecos.jsonl"


def arquivo_conferencias():
    return estado.DADOS / "usage.jsonl"


def acrescentar(caminho, registro):
    estado.DADOS.mkdir(exist_ok=True)
    with open(caminho, "a") as f:
        f.write("\n" + json.dumps(registro, ensure_ascii=False) + "\n")


def anotar_comeco(aviso):
    """Do aviso de abertura do Claude Code. Compactar não muda como a conversa começou."""
    if aviso.get("hook_event_name") == "SessionStart" and aviso.get("source") in COMECOS:
        acrescentar(arquivo_comecos(), {"sessao": str(aviso["session_id"]), "comeco": aviso["source"]})


def conferencias():
    return [d for d in linhas(arquivo_conferencias()) if "sessao" in d] if arquivo_conferencias().exists() else []


def conferir(aviso):
    """Compara o nosso US$ da conversa com o do Claude Code, do que ele entrega ao rodapé.
    Anota só quando algo muda. None enquanto não há resposta para medir."""
    sessao, principal = str(aviso["session_id"]), Path(aviso["transcript_path"])
    agentes = sorted((principal.parent / principal.stem / "subagents").rglob("agent-*.jsonl"))
    registros = Sessao(principal, agentes).registros()
    medidos = [r for r in registros if r["tokens"]]
    if not medidos:
        return None
    claude = (aviso.get("cost") or {}).get("total_cost_usd")
    if not isinstance(claude, (int, float)) or isinstance(claude, bool) or not 0 < claude < float("inf"):
        claude = None
    custos = [custo_de(r) for r in medidos]
    nosso = None if None in custos else sum(custos)
    comecos = [d.get("comeco") for d in linhas(arquivo_comecos()) if d.get("sessao") == sessao] \
        if arquivo_comecos().exists() else []
    motivo = COMECOS.get(comecos[-1], SEM_COMECO) if comecos else SEM_COMECO
    if not motivo and claude is None:
        motivo = "o Claude Code não informou o valor da conversa"
    if not motivo and nosso is None:
        motivo = "há modelo ou modo sem preço na nossa tabela"
    if not motivo and len(medidos) < len(registros):
        motivo = "há agente sem histórico para medir"
    if motivo:
        situacao = NAO_CONFERIDO
    else:
        situacao = BATEU if abs(nosso - claude) <= TOLERANCIA * claude else NAO_BATEU
    c = {"sessao": sessao, "estado": situacao, "motivo": motivo, "nosso": nosso, "claude": claude,
         "ate": max(r["data"] for r in medidos)}
    antes = next((x for x in reversed(conferencias()) if x["sessao"] == sessao), {})
    if any(antes.get(k) != v for k, v in c.items()):
        acrescentar(arquivo_conferencias(), {**c, "quando": time.time()})
    return c


def conferidas():
    """{sessão: até quando bateu}. Um "não conferido" posterior não desfaz o que já tinha sido conferido."""
    ultimas = {x["sessao"]: x for x in conferencias() if x.get("estado") != NAO_CONFERIDO}
    return {s: x.get("ate") or "" for s, x in ultimas.items() if x.get("estado") == BATEU}


def ultima_conferencia():
    todas = conferencias()
    if not todas:
        return None
    c = max(reversed(todas), key=lambda x: x.get("quando") or 0)
    quando, nosso, claude = momento(c.get("quando")), c.get("nosso"), c.get("claude")
    return {"dia": quando.strftime("%Y-%m-%d") if quando else "", "estado": c.get("estado"),
            "motivo": c.get("motivo"), "nosso": nosso, "claude": claude,
            "diferenca": abs(nosso - claude) / claude if nosso is not None and claude else None}


def parte():
    return {"total": {}, "nao_medidos": 0, "incompletos": 0}


def juntar(destino, r):
    if not r["tokens"]:
        destino["nao_medidos"] += 1
        return
    destino["incompletos"] += not r["completo"]
    gasto.somar(destino["total"], {r["modelo"]: r["tokens"]})


def validos():
    """O registrado, sem o que o painel mediu e sem a marca de agente cujo histórico apareceu depois."""
    todos, painel = list(registrados().values()), do_painel()
    com_historico = {r.get("acionamento") for r in todos if not r["id"].startswith("agente:")}
    return [r for r in todos if r.get("sessao") not in painel
            and not (r["id"].startswith("agente:") and r.get("acionamento") in com_historico)]


def resumo():
    """{desde, total, nao_medidos, incompletos, origens, pedidos, pastas_antigas}. Não inclui o do painel.
    Cada total é {modelo: {tipo: tokens}} ou "não medido". As origens somam o total; em cada pedido,
    os agentes (e a coordenação) somam o pedido, e as tarefas somam o agente."""
    todos = validos()
    geral = {"desde": min((r["data"] for r in todos if r["data"]), default=None), **parte(),
             "origens": {}, "pedidos": {}, "pastas_antigas": {}}
    donos = [geral]
    for r in todos:
        alvos = [geral, geral["origens"].setdefault(r["origem"], parte())]
        if r["antiga"]:
            alvos.append(geral["pastas_antigas"].setdefault(r["pasta"], parte()))
        p = geral["pedidos"].setdefault(r["pedido"] or SEM_PEDIDO, {**parte(), "branch": "", "agentes": {}})
        if r["pedido"] and r["branch"].startswith("pandorinha/"):
            p["branch"] = r["branch"]
        quem = r["agente"] or ("coordenação" if r["pedido"] else "conversa")
        ag = p["agentes"].setdefault(quem, {**parte(), "tarefas": {}})
        alvos += [p, ag, ag["tarefas"].setdefault(r["tarefa"] or gasto.SEM_TAREFA, parte())]
        for alvo in alvos:
            juntar(alvo, r)
        donos += alvos[1:]
    for dono in donos:
        dono["total"] = dono["total"] or gasto.NAO_MEDIDO
    return geral


NOMES = {"planejador": "Planejador", "construtor": "Construtor", "revisor": "Revisor",
         "seguranca": "Segurança", "coordenação": "Coordenação", "conversa": "Conversa"}


def momento(quando):
    """No horário deste computador, de uma data do histórico ou de um instante; None se não há."""
    try:
        if isinstance(quando, str):
            quando = datetime.fromisoformat(quando.replace("Z", "+00:00"))
        else:
            quando = datetime.fromtimestamp(quando)
        return quando.astimezone()
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def curto(texto):
    linha = (str(texto).strip().splitlines() or ["Pedido sem nome"])[0]
    return linha if len(linha) <= 80 else linha[:79] + "…"


def repartir(custo, partes):
    """Divide o US$ de um acionamento entre as tarefas, pelo preço de cada parte (ou pelos tokens)."""
    pesos = [preco.dos_modelos(m) for _, m in partes]
    if None in pesos or not sum(pesos):
        pesos = [sum(sum(v.get(t, 0) for t in gasto.TIPOS) for v in m.values()) for _, m in partes]
    todo = sum(pesos)
    return [(t, m, custo if custo is None else custo * (p / todo if todo else 1 / len(partes)))
            for (t, m), p in zip(partes, pesos)]


def medidas():
    """Cada medida dos dois registros, no mesmo formato. Só números, datas e nomes."""
    for a in gasto.acionamentos():
        total = a.get("total") or {}
        partes = [(x["tarefa"], x["modelos"]) for x in a.get("tarefas", [])] if total else []
        custo, estimado = a.get("custo"), False
        if custo is None:  # anterior ao registro do custo, ou parou no meio
            custo = preco.dos_modelos(total)
            estimado = custo is not None
        yield {"origem": "painel", "quando": a.get("inicio") or a.get("fim"), "antiga": False,
               "pedido": f"painel:{a['pedido']}", "titulo": curto(a.get("titulo", "")), "branch": "",
               "agente": a["agente"], "total": total, "completo": bool(a.get("completo")), "custo": custo,
               "estimado": estimado, "partes": repartir(custo, partes or [(None, {})]),
               "passos": (a.get("passos"), a.get("passos_incompletos"))}
    ate = conferidas()
    for r in validos():
        modelos = {r["modelo"]: r["tokens"]} if r["tokens"] else {}
        custo = custo_de(r)
        conferido = r.get("sessao") in ate and (r.get("data") or "") <= ate[r["sessao"]]
        yield {"origem": "terminal", "quando": r.get("data"), "antiga": bool(r.get("antiga")),
               "pedido": r.get("pedido") or SEM_PEDIDO, "titulo": "", "branch": r.get("branch") or "",
               "agente": r.get("agente") or ("coordenação" if r.get("pedido") else "conversa"),
               "total": modelos, "completo": bool(r.get("completo")), "custo": custo,
               "estimado": custo is not None and not conferido, "partes": [(r.get("tarefa"), modelos, custo)]}


def no(**extra):
    return {**extra, "novos": 0, "reaproveitados": 0, "medidos": 0, "nao_medidos": 0, "incompletos": 0,
            "custo": None, "estimado": 0, "sem_custo": 0}


def contar(alvo, modelos, completo, custo, estimado):
    somar_custo(alvo, custo, estimado)
    if not modelos:
        alvo["nao_medidos"] += 1
        return
    alvo["medidos"] += 1
    alvo["incompletos"] += not completo
    for valores in modelos.values():
        for tipo in gasto.TIPOS:
            alvo["reaproveitados" if tipo == "cache_leitura" else "novos"] += valores.get(tipo, 0)


def somar_custo(alvo, custo, estimado):
    """custo fica None enquanto nada tem valor; sem_custo conta o que ficou fora da soma;
    estimado é a parte da soma que não foi conferida."""
    if custo is None:
        alvo["sem_custo"] += 1
        return
    alvo["custo"] = (alvo["custo"] or 0) + custo
    if estimado:
        alvo["estimado"] += custo


def nome_do_pedido(p):
    if p["chave"] == SEM_PEDIDO:
        return "Sem pedido"
    if p["titulo"]:
        return p["titulo"]
    if p["chave"] == NAO_IDENTIFICADO:
        return "Pedido não identificado"
    dia = f" de {p['primeiro'][8:10]}/{p['primeiro'][5:7]}" if p["primeiro"] else ""
    entrega = f" ({p['branch'].removeprefix('pandorinha/')})" if p["branch"] else ""
    return f"Pedido do terminal{dia}{entrega}"


def maiores(nos):
    """Do que mais custou ao que menos (sem US$, pelos tokens); "sem tarefa" por último."""
    return sorted(nos, key=lambda x: (x["nome"] == gasto.SEM_TAREFA, -(x["custo"] or 0),
                                      -x["novos"] - x["reaproveitados"], x["nome"]))


def arquivo_base():
    return estado.DADOS / "linha-de-base.json"


def entregas_feitas():
    """Cada entrega com merge ligada ao painel: {numero, titulo, custo, retrabalho}. Custo é tudo o que o painel
    gastou nela, do pedido até o merge; None se algum acionamento ficou sem custo. Retrabalho: o Construtor
    foi acionado mais de uma vez. None se não deu para saber quais tiveram merge."""
    try:
        feitas = ideias.construidos()
    except (OSError, subprocess.SubprocessError):
        return None
    por_pedido = {}
    for a in gasto.acionamentos():
        por_pedido.setdefault(a.get("pedido"), []).append(a)
    ligadas, saida = gasto.entregas(), []
    for x in feitas:
        usados = [a for p in ligadas.get(x["numero"], ()) for a in por_pedido.get(p, [])]
        if not usados:
            continue  # não passou pelo painel
        custos = [a.get("custo") for a in usados]
        saida.append({"numero": x["numero"], "titulo": curto(x["titulo"]),
                      "custo": None if None in custos else sum(custos),
                      "retrabalho": sum(a.get("agente") == "construtor" for a in usados) > 1})
    return saida


def resumo_da_base(entregas):
    """Típica (mediana), faixa e retrabalho das entregas com custo conhecido."""
    custos = sorted(e["custo"] for e in entregas if e["custo"] is not None)
    medidas_ = [e for e in entregas if e["custo"] is not None]
    meio = len(custos) // 2
    return {"entregas": len(medidas_), "fora": len(entregas) - len(medidas_),
            "tipica": None if not custos else custos[meio] if len(custos) % 2 else (custos[meio - 1] + custos[meio]) / 2,
            "minimo": custos[0] if custos else None, "maximo": custos[-1] if custos else None,
            "retrabalho": sum(e["retrabalho"] for e in medidas_)}


def linha_de_base():
    """{atual, congelada, entregas}. A congelada só muda quando a pessoa manda (congelar_base)."""
    feitas = entregas_feitas()
    try:
        congelada = json.loads(arquivo_base().read_text())
    except (OSError, ValueError):
        congelada = None
    return {"atual": feitas is not None and resumo_da_base(feitas), "entregas": feitas,
            "congelada": congelada if isinstance(congelada, dict) else None}


def congelar_base():
    """Guarda a referência de hoje para os cortes do M5 compararem. Não sobrescreve uma já congelada."""
    if arquivo_base().exists():
        return False
    feitas = entregas_feitas()
    if not feitas:
        return False
    estado.DADOS.mkdir(exist_ok=True)
    dados = {**resumo_da_base(feitas), "data": datetime.now().strftime("%Y-%m-%d")}
    tmp = arquivo_base().with_suffix(".tmp")
    tmp.write_text(json.dumps(dados, ensure_ascii=False))
    os.replace(tmp, arquivo_base())
    return True


ENTREGAS_PARA_VALER = 3
CORTES_NOMES = ("Retrabalho do Construtor", "Tentativas repetidas", "Contexto lido em excesso")


def arquivo_cortes():
    return estado.DADOS / "cortes.json"


def ler_cortes():
    try:
        dados = json.loads(arquivo_cortes().read_text())
    except (OSError, ValueError):
        return []
    return [c for c in dados if isinstance(c, dict)] if isinstance(dados, list) else []


def gravar_cortes(cortes):
    estado.DADOS.mkdir(exist_ok=True)
    tmp = arquivo_cortes().with_suffix(".tmp")
    tmp.write_text(json.dumps(cortes, ensure_ascii=False))
    os.replace(tmp, arquivo_cortes())


def aplicar_corte(nome, feitas=None):
    """Registra o corte e guarda a linha de base de hoje como "antes" (nunca muda depois). Um ativo por vez.
    Só registro: o painel não muda nada sozinho. Levanta ValueError com o motivo se recusar."""
    if nome not in CORTES_NOMES:
        raise ValueError("Esse desperdício não existe.")
    cortes = ler_cortes()
    if any(c.get("estado") == "ativo" for c in cortes):
        raise ValueError("Já há um corte ativo: mantenha ou desfaça antes de aplicar outro.")
    feitas = entregas_feitas() if feitas is None else feitas
    if not feitas:
        raise ValueError("Não consegui conferir as entregas agora.")
    antes = resumo_da_base(feitas)
    if not antes["entregas"]:
        raise ValueError("Ainda não há entrega com custo medido para guardar o antes.")
    cortes.append({"nome": nome, "estado": "ativo", "data": datetime.now().strftime("%Y-%m-%d"),
                   "antes": antes, "vistas": sorted(e["numero"] for e in feitas)})
    gravar_cortes(cortes)


def encerrar_corte(decisao):
    """decisao: "mantido" ou "desfeito". Encerra o corte ativo."""
    if decisao not in ("mantido", "desfeito"):
        raise ValueError("Decisão inválida.")
    cortes = ler_cortes()
    for c in cortes:
        if c.get("estado") == "ativo":
            c["estado"] = decisao
            gravar_cortes(cortes)
            return
    raise ValueError("Não há corte ativo.")


def comparar_corte(c, feitas):
    """O "depois" conta só entregas que não existiam quando o corte foi aplicado."""
    vistas = set(c.get("vistas", ()))
    novas = [e for e in feitas if e["numero"] not in vistas] if feitas is not None else None
    if novas is None:
        return {**c, "depois": None, "falta": ENTREGAS_PARA_VALER, "veredito": "Não consegui conferir as entregas agora."}
    depois = resumo_da_base(novas)
    falta = max(0, ENTREGAS_PARA_VALER - depois["entregas"])
    veredito, antes = "", c["antes"]
    if falta:
        veredito = f"Juntando dados: {depois['entregas']} de {ENTREGAS_PARA_VALER} entregas novas."
    else:
        pior = depois["retrabalho"] * antes["entregas"] > antes["retrabalho"] * depois["entregas"]
        menos = depois["tipica"] < antes["tipica"]
        if pior:
            veredito = "O retrabalho piorou: vale desfazer." if not menos else "Custou menos, mas o retrabalho piorou: avalie desfazer."
        elif menos:
            veredito = "Vale manter: custo caiu e o retrabalho não subiu."
        else:
            veredito = "Sem ganho no custo: vale desfazer."
    return {**c, "depois": depois, "falta": falta, "veredito": veredito,
            "variacao": None if not (not falta and antes["tipica"]) else (depois["tipica"] - antes["tipica"]) / antes["tipica"],
            "piorou": bool(not falta and depois["retrabalho"] * antes["entregas"] > antes["retrabalho"] * depois["entregas"])}


def cortes_visao(feitas):
    cortes = ler_cortes()
    ativo = next((c for c in cortes if c.get("estado") == "ativo"), None)
    return {"ativo": comparar_corte(ativo, feitas) if ativo else None,
            "encerrados": [{"nome": c.get("nome"), "estado": c.get("estado"), "data": c.get("data")}
                           for c in cortes if c.get("estado") != "ativo"][-5:]}


def raio_x(lista, total):
    """Os até 3 maiores desperdícios, só do consumo medido (cada acionamento entra em um item só):
    tentativas repetidas (parou no meio e custo perdido), retrabalho (o Construtor acionado de novo no
    mesmo pedido) e contexto lido em excesso (cache relido nos demais). Sem custo medido, não há itens."""
    if not total or total <= 0:
        return {"itens": [], "aviso": "Ainda não há consumo medido suficiente para apontar desperdícios."}
    soma = {"tentativas": 0.0, "retrabalho": 0.0, "contexto": 0.0}
    vistos = set()
    for m in lista:
        if m["origem"] != "painel" or m["custo"] is None or not m["total"]:
            continue
        chave = (m["pedido"], m["agente"])
        if not m["completo"]:
            soma["tentativas"] += m["custo"]
        elif m["agente"] == "construtor" and chave in vistos:
            soma["retrabalho"] += m["custo"]
        else:
            leitura = [preco.custo(mod, {"cache_leitura": t.get("cache_leitura", 0)}, agente=True, uma_mensagem=False)
                       for mod, t in m["total"].items()]
            soma["contexto"] += sum(v for v in leitura if v)
        vistos.add(chave)
    nomes = {"retrabalho": ("Retrabalho do Construtor", "o Construtor refez a entrega no mesmo pedido"),
             "tentativas": ("Tentativas repetidas", "acionamentos que pararam no meio e foram refeitos"),
             "contexto": ("Contexto lido em excesso", "conversa relida do cache pelos agentes do painel")}
    itens = [{"nome": nomes[k][0], "detalhe": nomes[k][1], "custo": v, "parte": v / total}
             for k, v in soma.items() if v > 0]
    itens.sort(key=lambda i: -i["custo"])
    if not itens:
        return {"itens": [], "aviso": "Ainda não há consumo medido suficiente para apontar desperdícios."}
    return {"itens": itens[:3], "aviso": ""}


def visao():
    """O que a aba Consumo mostra, juntando o painel e o terminal. Origens, dias e pedidos somam o total;
    os agentes somam o pedido e as tarefas somam o agente."""
    total, antigas, desde = no(), no(), ""
    origens = {"painel": no(), "terminal": no()}
    dias, pedidos = {}, {}
    detalhes = {}  # (pedido, agente) do painel: o que cada acionamento viu
    lista = list(medidas())
    for m in lista:
        quando = momento(m["quando"])
        dia = quando.strftime("%Y-%m-%d") if quando else ""
        if dia and (not desde or dia < desde):
            desde = dia
        p = pedidos.setdefault(m["pedido"], no(chave=m["pedido"], origem=m["origem"], titulo=m["titulo"],
                                               branch="", primeiro="", ultimo=0.0, agentes={}))
        if dia:
            p["primeiro"] = min(p["primeiro"] or dia, dia)
        p["ultimo"] = max(p["ultimo"], quando.timestamp() if quando else 0.0)
        if m["pedido"] != SEM_PEDIDO and m["branch"].startswith("pandorinha/"):
            p["branch"] = m["branch"]
        ag = p["agentes"].setdefault(m["agente"], no(nome=NOMES.get(m["agente"], m["agente"]), tarefas={}))
        if m["origem"] == "painel":
            detalhes.setdefault((m["pedido"], m["agente"]), []).append(m["passos"])
        alvos = [total, origens[m["origem"]], dias.setdefault(dia, no(dia=dia)), p, ag]
        if m["antiga"]:
            alvos.append(antigas)
        for alvo in alvos:
            contar(alvo, m["total"], m["completo"], m["custo"], m["estimado"])
        for tarefa, modelos, custo in m["partes"]:
            nome = tarefa or gasto.SEM_TAREFA
            contar(ag["tarefas"].setdefault(nome, no(nome=nome)), modelos, m["completo"], custo, m["estimado"])
    ordem = sorted(pedidos.values(), key=lambda p: (p["chave"] != SEM_PEDIDO, p["ultimo"]), reverse=True)
    for p in ordem:
        p["nome"] = nome_do_pedido(p)
        for quem, ag in p["agentes"].items():
            if (p["chave"], quem) in detalhes:
                ag["detalhe"] = passos.resumo(detalhes[p["chave"], quem])
        p["agentes"] = maiores(p["agentes"].values())
        for ag in p["agentes"]:
            ag["tarefas"] = maiores(ag["tarefas"].values())
        for sobra in ("titulo", "branch", "primeiro", "ultimo"):
            del p[sobra]
    base = linha_de_base()
    return {"desde": desde, "total": total, "origens": origens, "antigas": antigas, "base": base,
            "raio_x": raio_x(lista, total["custo"]), "cortes": cortes_visao(base["entregas"]),
            "conferencia": ultima_conferencia(), "orcamento": orcamento.visao(),
            "dias": [dias[d] for d in sorted(dias, reverse=True)], "pedidos": ordem}


def main(aviso=""):
    # Chamado pelos hooks: não escreve nada na tela e nunca falha.
    try:
        anotar_comeco(json.loads(aviso))
    except Exception:
        pass
    try:
        registrar()
    except Exception:
        pass


if __name__ == "__main__":
    if sys.argv[1:] == ["congelar"]:
        print("Linha de base congelada." if congelar_base() else "Nada a congelar: já existe ou não há entregas.")
        sys.exit(0)
    main("" if sys.stdin.isatty() else sys.stdin.read())
    sys.exit(0)

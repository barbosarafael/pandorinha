#!/usr/bin/env python3
"""Construção pelo painel: do Construir até a PR. O painel é o coordenador: aciona um agente por vez,
mostra cada permissão pendente e espera a resposta. Nunca faz merge. Na dúvida, nega ou não começa.
A situação fica em painel/dados/obra.json (fora do Git); as permissões pendentes, só na memória."""
import contextlib, importlib.util, io, json, os, queue, re, secrets, shlex, shutil, signal, subprocess, sys, tempfile, threading, time, unicodedata
from pathlib import Path

import estado, ideias, pedido

GH = "gh"
HOOK = ".claude/hooks/bloquear_merge.py"
NEGA_MERGE = "Bash(gh pr merge *)"
# O que a sessão do agente carrega de .claude: ajustes, scripts dos hooks e instruções.
CARREGADOS = (".claude/settings.json", ".claude/hooks", ".claude/rules", ".claude/CLAUDE.md")
# O painel pergunta antes de cada alteração de arquivo, mesmo que algum ajuste a liberasse.
PERGUNTAR = ["Edit", "Write", "NotebookEdit", "Bash(git diff *--output*)"]
# Enviar e abrir a PR é do painel, só depois da revisão aprovada.
SO_DO_PAINEL = ["Bash(git push *)", "Bash(gh pr create *)", "Bash(python3 painel/rotina.py pr *)"]
NEGADO = "A pessoa negou no painel. Não tente fazer a mesma coisa por outro caminho."
VEZ_DO_MERGE = "revisar e fazer o merge da PR"
VEZ_DA_REVISAO = "decidir sobre a revisão"
RODANDO = ("construindo", "cancelando")
PARADAS = ("falhou", "cancelada", "interrompida", "reprovado")
BASICOS = ("id", "situacao", "pedido", "texto", "motivo", "etapa", "branch", "pr", "lista")
# O que o Tentar de novo precisa saber: próximo passo, commit antes dele, última reprovação,
# correções automáticas que restam, o sinal da entrega que esta construção marcou na lista e se a
# abertura da PR já foi tentada alguma vez.
NOVOS = {"passo": "construtor", "base": "", "parecer": "", "correcoes": 1, "marcada": "", "tentativas": 0,
         "pr_tentada": False}
CAMPOS = (*BASICOS, *NOVOS)
SILENCIO = 600  # segundos sem sinal do agente até avisar; nada é cancelado sozinho
FOLGA = 5       # segundos para ler o que sobrou depois que o agente saiu
NOMES = {"construtor": "Construtor", "revisor": "Revisor"}

trava = threading.RLock()     # protege a construção em memória
preparo = threading.Lock()    # um Construir ou Encerrar por vez
atual = None                  # a construção em andamento nesta execução do painel


class Parou(Exception):
    """A pessoa cancelou ou o painel foi desligado."""


class Falhou(Exception):
    pass


class Reprovada(Exception):
    pass


Recusado = pedido.Recusado


# --- situação guardada ---

def arquivo():
    return pedido.arquivo_obra()


def guardar(o):
    arquivo().parent.mkdir(exist_ok=True)
    tmp = arquivo().with_suffix(".tmp")
    tmp.write_text(json.dumps({k: o[k] for k in CAMPOS}, ensure_ascii=False))
    os.replace(tmp, arquivo())


def guardada():
    try:
        d = json.loads(arquivo().read_text())
        return {**{k: d[k] for k in BASICOS}, **antigos(d), **{k: d[k] for k in NOVOS if k in d}}
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError):
        return {**dict.fromkeys(BASICOS, ""), **NOVOS, "id": "ilegivel", "situacao": "falhou", "lista": None,
                "motivo": "Não consegui ler a construção guardada."}


def antigos(d):
    """Valores para uma construção guardada antes de existir o Tentar de novo."""
    reprovada = d["situacao"] == "reprovado"
    return {**NOVOS, "passo": "revisor" if d["etapa"] in ("revisor", "pr") and not reprovada else "construtor",
            "parecer": d["motivo"] if reprovada else "", "correcoes": 0 if reprovada else 1,
            "pr_tentada": d["etapa"] == "pr"}


def situacao():
    """A construção que o painel mostra; None se não houver."""
    with trava:
        if atual and atual["thread"].is_alive():
            return {**{k: atual[k] for k in CAMPOS}, "silencio": silencio(atual),
                    "permissoes": [{k: p[k] for k in ("id", "quem", "acao", "exato", "motivo")}
                                   for p in atual["permissoes"].values()]}
        o = guardada()
    if not o:
        return None
    if o["situacao"] in RODANDO:
        o.update(situacao="interrompida", motivo="O painel foi desligado durante a construção. O que foi feito "
                                                 "continua no computador e nada será retomado sozinho.")
    return {**o, "permissoes": [], "silencio": None}


def silencio(o):
    """Agente rodando sem dar sinal há tempo demais e sem esperar a pessoa; só avisa."""
    if o["situacao"] != "construindo" or not o["processo"] or o["permissoes"]:
        return None
    parado = time.monotonic() - o["sinal"]
    if parado < SILENCIO:
        return None
    return {"quem": NOMES[o["etapa"]], "minutos": int(parado // 60)}


def candidatas():
    """Entregas que o plano aprovado pode ser. Entrega com PR é tratada como talvez já mergeada:
    o Construir confere no GitHub antes de começar."""
    try:
        e = json.loads(estado.ARQUIVO.read_text()) if estado.ARQUIVO.exists() else estado.vazio()
        avanco = estado.semear(e)["avanco"]
        if any(not r["pr"] for _, _, r in estado.em_andamento(avanco)):
            return []
        saida = []
        for lista in ideias.listas():
            registro = avanco.get(lista["id"], {})
            item = next((x for x in lista["entregas"] if str(x["numero"]) not in registro), None)
            if item:
                saida.append({"lista": lista["id"], "nome": lista["nome"], "numero": item["numero"]})
        return saida
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        return []


# --- travas ---

def conferir_travas():
    """Sem o bloqueio de merge e de envio à main comprovadamente ativo, nada começa."""
    for ajuste in pedido.arquivos_de_ajuste():
        try:
            if not ajuste.exists():
                continue
            dados = json.loads(ajuste.read_text())
            desligado = [k for k in ("disableAllHooks", "allowManagedHooksOnly", "allowManagedPermissionRulesOnly")
                         if dados.get(k)]
        except (OSError, ValueError, AttributeError):
            raise Recusado(f"Não comecei: não consegui ler os ajustes do Claude em {ajuste}.")
        if desligado:
            raise Recusado(f"Não comecei: os ajustes em {ajuste} podem desligar as travas ({', '.join(desligado)}).")
    try:
        projeto = json.loads((estado.RAIZ / ".claude" / "settings.json").read_text())
        negado = NEGA_MERGE in projeto["permissions"]["deny"]
        ligado = any(g.get("matcher") == "Bash|mcp__.*" and any(
            h.get("type") == "command" and "bloquear_merge.py" in h.get("command", "") for h in g["hooks"])
            for g in projeto["hooks"]["PreToolUse"])
        for comando, esperado in (("gh pr merge 1", 2), ("git push origin main", 2), ("git status", 0)):
            r = subprocess.run([sys.executable, str(estado.RAIZ / HOOK)], capture_output=True, text=True, timeout=20,
                               input=json.dumps({"tool_name": "Bash", "tool_input": {"command": comando},
                                                 "cwd": str(estado.RAIZ)}))
            ligado = ligado and r.returncode == esperado
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        raise Recusado("Não comecei: não consegui conferir as travas de merge e de envio à main.")
    if not (negado and ligado):
        raise Recusado("Não comecei: as travas de merge e de envio à main não estão ativas.")


def conferir_ajustes():
    """O que a sessão carrega de .claude, salvo em commit ou não, tem de ser igual ao da main."""
    da_main = {}
    for item in git("ls-tree", "-r", "-z", "main", "--", *CARREGADOS).split("\0"):
        if item:
            dados, caminho = item.split("\t", 1)
            da_main[caminho] = dados.split()[2]
    aqui = []
    for nome in CARREGADOS:
        alvo = estado.RAIZ / nome
        if alvo.is_symlink() or alvo.is_file():
            aqui.append(alvo)
        for pasta, subpastas, arquivos in os.walk(alvo) if not alvo.is_symlink() else ():
            subpastas[:] = [x for x in subpastas if x != "__pycache__" or Path(pasta, x).is_symlink()]
            aqui += [Path(pasta, x) for x in arquivos]
            aqui += [Path(pasta, x) for x in subpastas if Path(pasta, x).is_symlink()]
    agora = {}
    for alvo in aqui:
        caminho = alvo.relative_to(estado.RAIZ).as_posix()
        # Atalho (link) nunca é igual: o conteúdo pode mudar por fora.
        agora[caminho] = "atalho" if alvo.is_symlink() else git("hash-object", "--", caminho)
    diferentes = sorted(x for x in {*da_main, *agora} if da_main.get(x) != agora.get(x))
    if (estado.RAIZ / ".claude").is_symlink():
        diferentes = [".claude"]
    if diferentes:
        raise Recusado("os ajustes do projeto em .claude diferem da main (" + visivel(", ".join(diferentes)) +
                       "), então não seriam as mesmas travas e permissões")


def copiar_travas(texto=None):
    """Cópia do bloqueio fora do projeto: alterar o projeto durante a construção não a desliga."""
    pasta = Path(tempfile.mkdtemp(prefix="pandorinha-travas-"))
    copia = pasta / "bloquear_merge.py"
    if texto is None:
        shutil.copyfile(estado.RAIZ / HOOK, copia)
    else:
        copia.write_text(texto)
    spec = importlib.util.spec_from_file_location("trava_" + secrets.token_hex(4), copia)
    modulo = importlib.util.module_from_spec(spec)
    antes, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(modulo)
    finally:
        sys.dont_write_bytecode = antes
    return copia, modulo


def bloqueado(o, ferramenta, entrada):
    """O que o bloqueio recusa nem chega a ser perguntado."""
    if ferramenta.startswith("mcp__"):
        return True
    if ferramenta != "Bash":
        return False
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            o["trava"].verificar(entrada["command"], str(estado.RAIZ))
    except (SystemExit, Exception):
        return True
    return False


def ajustes_da_sessao(copia):
    hook = f"{shlex.quote(sys.executable)} {shlex.quote(str(copia))}"
    return json.dumps({
        "permissions": {"ask": PERGUNTAR, "deny": [NEGA_MERGE, *SO_DO_PAINEL], "disableBypassPermissionsMode": "disable"},
        "hooks": {"PreToolUse": [{"matcher": "Bash|mcp__.*", "hooks": [{"type": "command", "command": hook}]}]}})


# --- agentes e permissões ---

def instrucoes(nome, texto=None):
    texto = texto or (estado.RAIZ / ".claude" / "agents" / f"{nome}.md").read_text()
    _, cabecalho, corpo = texto.split("---\n", 2)
    campos = dict(x.split(":", 1) for x in cabecalho.splitlines() if ":" in x)
    return {"modelo": campos.get("model", "sonnet").strip(),
            "ferramentas": campos["tools"].replace(" ", ""), "sistema": corpo.strip()}


def comando(o, nome):
    a = o["agentes"][nome]
    # Só os ajustes do projeto: liberações pessoais deste computador não valem aqui.
    return [pedido.CLAUDE, "--print", "--input-format=stream-json", "--output-format=stream-json", "--verbose",
            "--permission-prompts=host", "--permission-prompt-tool=stdio", "--permission-mode=manual",
            "--setting-sources=project", f"--settings={ajustes_da_sessao(o['copia'])}",
            f"--model={a['modelo']}", f"--tools={a['ferramentas']}", "--strict-mcp-config",
            "--disable-slash-commands", "--no-session-persistence",
            f"--append-system-prompt={a['sistema']}\n\nVocê foi acionado pelo painel. Rode tudo em primeiro plano."]


def ambiente():
    # Em segundo plano, um pedido de permissão poderia não chegar à pessoa.
    return {**pedido.ambiente(), "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1"}


def visivel(texto):
    """Caracteres invisíveis aparecem escritos: a pessoa vê exatamente o que vai aprovar."""
    return "".join(c if c in "\n\t" or not unicodedata.category(c).startswith(("C", "Zl", "Zp"))
                   else f"\\u{ord(c):04x}" for c in texto)


def descrever(ferramenta, entrada):
    """(ação em palavras de produto, ação exata)."""
    caminho = entrada.get("file_path") or entrada.get("notebook_path")
    if ferramenta in ("Edit", "Write", "NotebookEdit") and isinstance(caminho, str):
        alvo = Path(os.path.realpath(estado.RAIZ / caminho))
        raiz = Path(os.path.realpath(estado.RAIZ))
        if not alvo.is_relative_to(raiz):
            acao = "alterar um arquivo FORA do projeto"
        elif alvo.relative_to(raiz).as_posix().startswith(estado.FABRICA):
            acao = "alterar as regras da fábrica"
        else:
            acao = "alterar um arquivo do projeto"
    elif ferramenta == "Bash":
        acao = "rodar um comando"
    else:
        acao = "usar a ferramenta " + ferramenta
    partes = [ferramenta]
    for chave, valor in entrada.items():
        if ferramenta == "Bash" and chave == "description":
            continue  # aparece como motivo
        valor = valor if isinstance(valor, str) else json.dumps(valor, ensure_ascii=False)
        partes.append(f"[{chave}]\n{valor}")
    return visivel(acao), visivel("\n".join(partes))


def escrever(processo, o, mensagem):
    with o["escrita"]:
        processo.stdin.write(json.dumps(mensagem, ensure_ascii=False) + "\n")
        processo.stdin.flush()


def responder_ao_claude(processo, o, pedido_id, resposta):
    escrever(processo, o, {"type": "control_response",
                           "response": {"subtype": "success", "request_id": pedido_id, "response": resposta}})


def controle(processo, o, nome, mensagem):
    """Um pedido do Claude ao painel. Só permissão é aceita; ela espera a pessoa, sem prazo."""
    pedido_id, r = mensagem.get("request_id"), mensagem.get("request") or {}
    if r.get("subtype") != "can_use_tool":
        escrever(processo, o, {"type": "control_response", "response": {
            "subtype": "error", "request_id": pedido_id, "error": "não atendido pelo painel"}})
        return
    ferramenta, entrada = r.get("tool_name"), r.get("input")
    if not isinstance(ferramenta, str) or not isinstance(entrada, dict) or bloqueado(o, ferramenta, entrada):
        responder_ao_claude(processo, o, pedido_id, {
            "behavior": "deny", "message": "Pandorinha bloqueou: merge, envio à main ou pedido que não dá para conferir."})
        return
    acao, exato = descrever(ferramenta, entrada)
    # O nome do arquivo e a frase padrão do Claude não são motivo.
    caminho = str(entrada.get("file_path") or entrada.get("notebook_path") or "")
    motivos = [x.strip() for x in (entrada.get("description"), r.get("description"), r.get("decision_reason"))
               if isinstance(x, str) and x.strip() and x.strip() != "This command requires approval"
               and not caminho.endswith(x.strip())]
    ident = secrets.token_hex(8)
    with trava:
        o["permissoes"][ident] = {
            "id": ident, "quem": NOMES[nome], "acao": acao, "exato": exato,
            "motivo": visivel(" | ".join(dict.fromkeys(motivos))) or "O agente não informou o motivo.",
            "pedido_id": pedido_id, "entrada": entrada, "processo": processo}


def responder(ident, permitir):
    with trava:
        o = atual
        p = o["permissoes"].get(ident) if o and not o["parar"] else None
        if not p:
            raise Recusado("Esse pedido de permissão já não está esperando.")
        del o["permissoes"][ident]
        o["sinal"] = time.monotonic()  # o tempo esperando a pessoa não é silêncio do agente
    resposta =({"behavior": "allow", "updatedInput": p["entrada"]} if permitir is True
                else {"behavior": "deny", "message": NEGADO})
    try:
        responder_ao_claude(p["processo"], o, p["pedido_id"], resposta)
    except (OSError, ValueError):
        raise Recusado("O agente já não está esperando essa resposta.")


def processos():
    """(pid, pai, sessão) de cada processo deste computador."""
    for stat in Path("/proc").glob("[0-9]*/stat"):
        try:
            campos = stat.read_text().rsplit(")", 1)[1].split()
            yield int(stat.parent.name), int(campos[1]), int(campos[3])
        except (OSError, ValueError, IndexError):
            continue


def descendentes(pid):
    filhos = {}
    for filho, pai, _ in processos():
        filhos.setdefault(pai, []).append(filho)
    fila, saida = [pid], []
    while fila:
        for filho in filhos.get(fila.pop(), []):
            saida.append(filho)
            fila.append(filho)
    return saida


def matar_tudo(processo):
    """Para o agente e os comandos que ele abriu, inclusive os em grupo próprio e os que
    continuaram em segundo plano depois de o agente sair."""
    if not processo:
        return
    outros = set(descendentes(processo.pid)) if processo.poll() is None else set()
    # O agente abre a própria sessão: quem ficou nela é dele, mesmo já sem pai.
    outros.update(pid for pid, _, sessao in processos() if sessao == processo.pid)
    pedido.matar(processo)
    for pid in outros:
        with contextlib.suppress(OSError):
            os.kill(pid, signal.SIGKILL)


def conferir_parada(o):
    if o["parar"]:
        raise Parou


def linhas_do_agente(o, processo):
    """O que o agente escreve. Nunca fica preso: um comando em segundo plano pode segurar a saída
    aberta, então a leitura para ao cancelar ou pouco depois de o agente sair."""
    fila = queue.Queue()

    def ler():
        with contextlib.suppress(OSError, ValueError):
            for linha in processo.stdout:
                fila.put(linha)
        fila.put(None)
        processo.stdout.close()

    threading.Thread(target=ler, daemon=True).start()
    limite = None
    while not o["parar"]:
        if processo.poll() is not None:
            limite = limite or time.monotonic() + FOLGA
            if time.monotonic() > limite:
                return
        try:
            linha = fila.get(timeout=0.2)
        except queue.Empty:
            continue
        if linha is None:
            return
        o["sinal"] = time.monotonic()
        yield linha


def rodar_agente(o, nome, entrada):
    """Uma sessão do agente. Devolve a resposta final; qualquer outro fim é falha."""
    conferir_parada(o)
    try:
        conferir_travas()
        pedido.conferir_assinatura()
    except Recusado as motivo:
        raise Falhou(str(motivo))
    with trava:
        o["etapa"] = o["inacabado"] = nome
        guardar(o)
    final = None
    estado.gravar("agente", ["SubagentStart", nome])
    try:
        with tempfile.TemporaryFile("w+") as erros:
            with trava:
                conferir_parada(o)
                o["sinal"] = time.monotonic()
                o["processo"] = processo = subprocess.Popen(
                    comando(o, nome), cwd=estado.RAIZ, env=ambiente(), stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE, stderr=erros, text=True, start_new_session=True)
            try:
                escrever(processo, o, {"type": "user", "message": {"role": "user", "content": entrada},
                                       "parent_tool_use_id": None, "session_id": ""})
                for linha in linhas_do_agente(o, processo):
                    try:
                        m = json.loads(linha)
                        tipo = m.get("type")
                    except (ValueError, AttributeError):
                        continue
                    if tipo == "control_request":
                        controle(processo, o, nome, m)
                    elif tipo == "control_cancel_request":
                        with trava:
                            for ident, p in list(o["permissoes"].items()):
                                if p["pedido_id"] == m.get("request_id"):
                                    del o["permissoes"][ident]
                    elif tipo == "result":
                        final = m
                        break
                with contextlib.suppress(OSError):
                    processo.stdin.close()
                try:
                    processo.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    pass
            except (BrokenPipeError, ValueError):
                pass  # o Claude saiu antes: o motivo vem abaixo
            finally:
                matar_tudo(processo)
                processo.wait()
                with trava:
                    o["permissoes"].clear()
                    o["processo"] = None
                with contextlib.suppress(OSError):
                    processo.stdin.close()
            erros.seek(0)
            detalhe = erros.read().strip()
    finally:
        estado.gravar("agente", ["SubagentStop", nome])
    terminou = bool(final) and not final.get("is_error") and final.get("subtype") == "success"
    if terminou:
        o["inacabado"] = ""  # quem terminou não aparece como interrompido
    conferir_parada(o)
    texto = str((final or {}).get("result") or "").strip()
    if not terminou:
        raise Falhou(f"O {NOMES[nome]} não terminou: {(texto or detalhe or 'sem resposta')[-500:]}")
    return texto


# --- etapas ---

def git(*args):
    r = subprocess.run(["git", *args], cwd=estado.RAIZ, capture_output=True, text=True, timeout=120)
    if r.returncode:
        raise Falhou(f"git {args[0]} falhou: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout.strip()


def conferir_branch(o):
    if git("branch", "--show-current") != o["branch"]:
        raise Falhou("A branch do projeto mudou durante a construção.")
    if git("status", "--porcelain"):
        raise Falhou("Ficaram mudanças não salvas no projeto.")
    return git("rev-parse", "HEAD")


def anotar(o, **campos):
    with trava:
        o.update(campos)
        guardar(o)


def construir_etapa(o, entrada):
    # A base só muda quando o passo termina: commit salvo antes de uma interrupção continua valendo.
    if not o["base"]:
        anotar(o, base=git("rev-parse", "HEAD"))
    rodar_agente(o, "construtor", entrada)
    if conferir_branch(o) == o["base"]:
        raise Falhou("O Construtor terminou sem salvar nenhuma mudança (uma permissão negada pode ser o motivo).")
    anotar(o, passo="revisor", base="")


def revisar(o, entrada):
    """(aprovado, commit revisado, resposta do revisor)."""
    commit = conferir_branch(o)
    estado.gravar("limpar-parecer", [])
    texto = rodar_agente(o, "revisor", entrada)
    if conferir_branch(o) != commit:
        raise Falhou("O projeto mudou durante a revisão.")
    p = json.loads(estado.ARQUIVO.read_text()).get("parecer") or {}
    linha = next((x for x in texto.splitlines() if x.strip()), "").strip(" #*`_>")
    if p.get("commit") != commit:
        raise Falhou("O Revisor terminou sem registrar o parecer deste commit.")
    if p.get("pode") is True and linha.startswith("APROVADO"):
        return True, commit, texto
    if p.get("pode") is False:
        return False, commit, texto
    raise Falhou("O parecer do Revisor está contraditório: não é seguro abrir a PR.")


def pr_da_branch(branch):
    """A PR já aberta desta branch, para não abrir outra; vazio se não houver nenhuma."""
    try:
        r = subprocess.run([GH, "pr", "list", f"--head={branch}", "--state=all", "--json", "url,state"],
                           cwd=estado.RAIZ, capture_output=True, text=True, timeout=60)
        if r.returncode:
            raise ValueError
        achadas = [(x["url"], x["state"]) for x in json.loads(r.stdout)]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        raise Falhou("Não consegui conferir no GitHub se já existe PR desta branch: não enviei nem abri outra.")
    for url, situacao_da_pr in achadas:
        if situacao_da_pr == "OPEN" and re.fullmatch(estado.PR, url):
            return url
    if achadas:
        raise Falhou(f"Esta branch já teve uma PR, mergeada ou fechada ({achadas[0][0]}): não abri outra.")
    return ""


def abrir_pr(o, commit):
    with trava:
        conferir_parada(o)
        o["etapa"] = "pr"  # a partir daqui o cancelamento é recusado
        guardar(o)
    try:
        conferir_travas()
    except Recusado as motivo:
        raise Falhou(str(motivo))
    if not o["branch"].startswith("pandorinha/") or conferir_branch(o) != commit:
        raise Falhou("O que seria enviado não é o que foi revisado.")
    existente = pr_da_branch(o["branch"]) if o["tentativas"] else ""
    git("push", "-u", "origin", "HEAD")
    if existente:
        o["pr"] = existente
    else:
        mudou = json.loads(estado.ARQUIVO.read_text())["parecer"]["mudou"]
        titulo = o["pedido"].strip().splitlines()[0][:70]
        corpo = f"## O que mudou\n{mudou}\n\n## Plano aprovado no painel\n{o['texto']}"
        anotar(o, pr_tentada=True)  # antes: a resposta pode se perder com a PR já criada
        r = subprocess.run([GH, "pr", "create", "--base=main", f"--title={titulo}", f"--body={corpo}"],
                           cwd=estado.RAIZ, capture_output=True, text=True, timeout=120)
        achado = re.search(estado.PR, r.stdout)
        if r.returncode or not achado:
            raise Falhou(f"A branch foi enviada, mas a PR não foi aberta: {(r.stderr or r.stdout).strip()[-300:]}")
        o["pr"] = achado[0]
    estado.gravar("entrega", [o["pr"], commit])
    if (json.loads(estado.ARQUIVO.read_text()).get("entrega") or {}).get("pr") != o["pr"]:
        raise Falhou(f"A PR foi aberta ({o['pr']}), mas não consegui registrá-la.")


def trabalhar(o):
    plano = f"Plano aprovado:\n{o['texto']}\n\nPedido:\n{o['pedido']}"
    construir = (f"{plano}\n\nImplemente o plano na branch atual ({o['branch']}) e faça commit. "
                 "Não envie e não abra PR: o painel faz isso depois da revisão.")
    revisao = f"{plano}\n\nRevise a branch atual ({o['branch']})."
    if o["tentativas"]:
        construir += ("\n\nEsta é uma nova tentativa: confira o que já foi feito na branch (commits e mudanças "
                      "não salvas), aproveite e salve o que faz parte do plano. Não descarte nada.")
    fim, motivo = "falhou", ""
    try:
        registrar(o)
        if not o["tentativas"]:  # no Tentar de novo a branch já está pronta
            git("switch", "-c", o["branch"])
        while True:
            if o["passo"] == "construtor":
                correcao = f"\n\nA revisão reprovou. Corrija estes apontamentos:\n{o['parecer']}" if o["parecer"] else ""
                construir_etapa(o, construir + correcao)
            anterior = f"\nNova rodada. Na anterior foi pedido:\n{o['parecer']}" if o["parecer"] else ""
            aprovado, commit, parecer = revisar(o, revisao + anterior)
            if aprovado:
                break
            repetir = o["correcoes"] > 0
            anotar(o, parecer=parecer, passo="construtor", correcoes=0)
            if not repetir:
                raise Reprovada(parecer)
        abrir_pr(o, commit)
        fim = "entregue"
    except Parou:
        fim, motivo = o["parar"], "Construção interrompida a seu pedido. Nada do que foi feito foi apagado."
    except Reprovada as erro:
        vezes = "de novo" if o["tentativas"] else "duas vezes"
        sobre_a_pr = ("A abertura da PR já foi tentada antes: confira no GitHub se ela existe."
                      if o["pr_tentada"] else "Nenhuma PR foi aberta.")
        fim, motivo = "reprovado", f"O Revisor reprovou {vezes}. {sobre_a_pr}\n{erro}"
    except (Exception, SystemExit) as erro:  # nenhuma falha pode deixar o painel "construindo" para sempre
        motivo = str(erro) or type(erro).__name__
        if o["parar"]:
            fim, motivo = o["parar"], "Construção interrompida a seu pedido. Nada do que foi feito foi apagado."
    finally:
        finalizar(o, fim, motivo)


def soltar_entrega(o):
    """Desfaz só a marca feita por esta construção: não a de uma entrega iniciada depois no terminal."""
    if o["marcada"]:
        estado.gravar("soltar-entrega", [str(o["marcada"])])
        o["marcada"] = ""


def finalizar(o, fim, motivo):
    avisos = []
    try:
        if fim != "entregue":
            if o["inacabado"]:
                estado.gravar("interrompido", [o["inacabado"]])
            soltar_entrega(o)
        if fim == "entregue":
            estado.gravar("aguardar", [VEZ_DO_MERGE])
        elif fim == "reprovado":
            estado.gravar("aguardar", [VEZ_DA_REVISAO])
    except (Exception, SystemExit) as erro:
        avisos.append(f"Não consegui atualizar o andamento: {erro}.")
    try:
        # Só volta para a main se não houver nada para perder.
        if git("status", "--porcelain"):
            avisos.append("Há mudanças não salvas: o projeto ficou nesta branch, sem descartar nada.")
        else:
            git("switch", "main")
    except Exception as erro:
        avisos.append(f"Não consegui voltar para a main: {erro}.")
    shutil.rmtree(o["copia"].parent, ignore_errors=True)
    with trava:
        o.update(situacao=fim, motivo="\n".join(x for x in [motivo, *avisos] if x))
        if fim == "desligado":
            o.update(situacao="interrompida", motivo="O painel foi desligado durante a construção. Nada do que foi "
                                                     "feito foi apagado e nada será retomado sozinho.")
        guardar(o)


# --- ações da pessoa ---

def conferir_terminal():
    terminal = pedido.do_terminal()
    if terminal:
        raise Recusado(terminal["motivo"])
    try:
        e = json.loads(estado.ARQUIVO.read_text()) if estado.ARQUIVO.exists() else estado.vazio()
        rodando = any(a.get("desde") for a in e["agentes"].values())
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise Recusado("Não consegui ler o andamento do terminal.")
    if rodando:
        raise Recusado("Há um agente trabalhando no terminal.")


def conferir_entrega(lista):
    """A entrega marcada ainda é a próxima, segundo o GitHub? Não grava nada."""
    e = json.loads(estado.ARQUIVO.read_text()) if estado.ARQUIVO.exists() else estado.vazio()
    avanco = estado.conferir_avanco(estado.semear(e)["avanco"])
    ocupada = estado.em_andamento(avanco)
    if ocupada:
        raise Recusado(f"Uma entrega por vez: a entrega {ocupada[0][1]} da lista {ocupada[0][0]} ainda está em "
                       "andamento ou sem merge confirmado.")
    for item in ideias.marcar(ideias.listas(), avanco):
        if item["id"] == lista.get("lista"):
            if any(x["situacao"] == "proxima" and x["numero"] == lista.get("numero") for x in item["entregas"]):
                return {"lista": item["id"], "numero": lista["numero"]}
    raise Recusado("Essa já não é a próxima entrega da lista. Recarregue o painel.")


def registrar(o):
    """Os mesmos registros que o terminal faz antes de construir."""
    estado.gravar("novo", [" ".join(o["pedido"].split())])
    estado.gravar("correcao", ["sim" if pedido.traz(o["texto"], pedido.CORRECAO) else "nao"])
    if o["lista"]:
        estado.gravar("proxima", [o["lista"]["lista"]])
        alvo = json.loads(estado.ARQUIVO.read_text()).get("alvo")
        if alvo != o["lista"]:
            raise Falhou("Não consegui registrar a entrega da lista.")
        sinal = secrets.token_hex(8)
        anotar(o, marcada=sinal)  # antes de marcar: desligar no meio não deixa marca sem dono
        estado.gravar("comecar-entrega", [sinal])
    estado.gravar("resultado", ["planejador", o["texto"]])


def construir(ident, lista=None):
    global atual
    if not preparo.acquire(blocking=False):
        raise Recusado("Já estou preparando uma construção.")
    try:
        if arquivo().exists():
            raise Recusado("Há uma construção no painel. Encerre antes.")
        plano = pedido.aprovado()
        if not plano or plano["situacao"] != "aprovado" or plano["id"] != ident or pedido.atual:
            raise Recusado("Esse plano já não é o que está no painel.")
        if pedido.bloqueio(plano["texto"]):
            raise Recusado(pedido.bloqueio(plano["texto"]))
        conferir_terminal()
        try:
            pedido.conferir_assinatura()
        except Recusado as motivo:
            raise Recusado(f"Não comecei: {motivo}.")
        conferir_travas()
        try:
            if git("status", "--porcelain"):
                raise Recusado("Não comecei: há mudanças não salvas no projeto.")
            git("switch", "main")
            git("pull", "--ff-only")
            conferir_travas()  # de novo, já com a main atualizada
            if lista is not None:
                if not isinstance(lista, dict):
                    raise Recusado("Entrega de lista inválida.")
                lista = conferir_entrega(lista)
            agentes = {nome: instrucoes(nome) for nome in NOMES}
            copia, modulo = copiar_travas()
        except (Falhou, OSError, ValueError, KeyError, subprocess.SubprocessError) as erro:
            raise Recusado(f"Não comecei: {erro}")
        o = nova({**NOVOS, "pedido": plano["pedido"], "texto": plano["texto"], "etapa": "", "pr": "",
                  "lista": lista, "branch": f"pandorinha/painel-{secrets.token_hex(4)}"}, agentes, copia, modulo)
        with pedido.trava:
            if (pedido.aprovado() or {}).get("id") != ident:
                raise Recusado("Esse plano já não é o que está no painel.")
            guardar(o)
            pedido.arquivo_aprovado().unlink()
        with trava:
            atual = o
            o["thread"].start()
    finally:
        preparo.release()


def nova(campos, agentes, copia, modulo):
    """Uma execução em memória; o id é novo, para uma tela antiga não agir sobre ela."""
    o = {**campos, "id": secrets.token_hex(8), "situacao": "construindo", "motivo": "", "parar": "",
         "processo": None, "inacabado": "", "sinal": 0, "permissoes": {}, "escrita": threading.Lock(),
         "agentes": agentes, "copia": copia, "trava": modulo}
    o["thread"] = threading.Thread(target=trabalhar, args=(o,), daemon=True)
    return o


def fechar_relogio(g):
    """Painel desligado à força pode ter deixado o relógio do agente aberto."""
    if g["etapa"] in NOMES and estado.ARQUIVO.exists():
        if json.loads(estado.ARQUIVO.read_text())["agentes"][g["etapa"]].get("desde"):
            estado.gravar("interrompido", [g["etapa"]])


def preparar_branch(g):
    """Volta para a branch da construção sem descartar nada; True se há mudanças não salvas nela."""
    onde, sujo = git("branch", "--show-current"), bool(git("status", "--porcelain"))
    if onde != g["branch"]:
        if sujo:
            raise Recusado("há mudanças não salvas no projeto, fora da branch desta construção")
        if git("branch", "--list", g["branch"]):
            git("switch", g["branch"])
        elif not g["etapa"] and not g["tentativas"]:  # parou antes de criar a branch
            git("switch", "-c", g["branch"], "main")
        else:
            raise Recusado(f"a branch {g['branch']} não existe mais neste computador")
    try:
        conferir_ajustes()  # antes das travas, que rodam o bloqueio da branch
        conferir_travas()  # de novo, já com os arquivos da branch
    except (Recusado, Falhou):
        if onde != g["branch"]:
            git("switch", onde or "main")
        raise
    return sujo


def tentar(ident):
    """Continua a construção parada: mesmo plano, mesma branch, mesmas travas e permissões."""
    global atual
    if not preparo.acquire(blocking=False):
        raise Recusado("Já estou preparando uma construção.")
    copia = None
    try:
        s = situacao()
        if not s or s["id"] != ident or s["situacao"] not in PARADAS or ident == "ilegivel":
            raise Recusado("Essa construção não pode ser tentada de novo.")
        g = guardada()
        try:
            if not g["branch"].startswith("pandorinha/"):
                raise Recusado("a branch guardada não é de uma construção")
            if g["situacao"] in RODANDO:
                fechar_relogio(g)
            conferir_terminal()
            pedido.conferir_assinatura()
            if git("branch", "--show-current") == g["branch"]:
                conferir_ajustes()
            conferir_travas()
            # Bloqueio e instruções vêm da main: o que a construção alterou não vale para ela mesma.
            agentes = {nome: instrucoes(nome, git("show", f"main:.claude/agents/{nome}.md")) for nome in NOMES}
            copia, modulo = copiar_travas(git("show", f"main:{HOOK}") + "\n")
            if g["lista"]:
                if g["marcada"]:  # sobrou de um painel desligado à força
                    soltar_entrega(g)
                    guardar(g)
                conferir_entrega(g["lista"])
            if preparar_branch(g):
                g.update(passo="construtor")
        except (Recusado, Falhou, OSError, ValueError, KeyError, subprocess.SubprocessError) as erro:
            if copia:
                shutil.rmtree(copia.parent, ignore_errors=True)
            raise Recusado(f"Não dá para tentar de novo: {str(erro).removeprefix('Não comecei: ').rstrip('.')}.")
        # A etapa "pr" é da tentativa anterior: se ficasse, a nova não poderia ser cancelada nem parada.
        etapa = "" if g["etapa"] == "pr" else g["etapa"]
        o = nova({**g, "etapa": etapa, "tentativas": g["tentativas"] + 1}, agentes, copia, modulo)
        with trava:
            guardar(o)
            atual = o
            o["thread"].start()
    finally:
        preparo.release()


def cancelar(ident):
    with trava:
        o = atual
        if not o or o["id"] != ident or not o["thread"].is_alive() or o["situacao"] not in RODANDO:
            raise Recusado("Essa construção já não está em andamento.")
        if o["etapa"] == "pr":
            raise Recusado("A PR já está sendo aberta: espere terminar.")
        o.update(parar="cancelada", situacao="cancelando")
        o["permissoes"].clear()
        matar_tudo(o["processo"])


def encerrar(ident):
    """Tira do painel uma construção terminada. Não apaga branch, arquivo nem PR."""
    with preparo:
        o = situacao()
        if not o or o["id"] != ident or o["situacao"] in RODANDO:
            raise Recusado("Essa construção não pode ser encerrada agora.")
        if estado.ARQUIVO.exists():
            e = json.loads(estado.ARQUIVO.read_text())
            if o["situacao"] != "entregue":
                for nome in NOMES:  # painel desligado à força pode ter deixado relógio aberto
                    if e["agentes"][nome].get("desde"):
                        estado.gravar("interrompido", [nome])
                soltar_entrega(guardada())
            if e.get("aguardando") in (VEZ_DO_MERGE, VEZ_DA_REVISAO):
                estado.gravar("liberar", [])
        arquivo().unlink()


def desligar():
    """Ao desligar o painel a construção para; o que foi feito fica, e nada é retomado."""
    with trava:
        o = atual
        if not o or not o["thread"].is_alive():
            return
        if o["etapa"] != "pr":
            o["parar"] = "desligado"
            o["permissoes"].clear()
            matar_tudo(o["processo"])
    o["thread"].join(timeout=60)

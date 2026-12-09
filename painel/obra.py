#!/usr/bin/env python3
"""Construção pelo painel: do Construir até a PR, o que só guarda uma lista ou uma ideia, a remoção de uma tarefa do Backlog e o desfazer de uma entrega. O painel é o coordenador: aciona um agente por vez.
Quem constrói e quem revisa roda com permissão total, sem perguntar nada; a Segurança só lê.
Nunca faz merge. Na dúvida, não começa.
A situação fica em painel/dados/obra.json (fora do Git)."""
import contextlib, importlib.util, io, json, os, queue, re, secrets, shlex, shutil, signal, subprocess, sys, tempfile, threading, time, unicodedata
from pathlib import Path

import anexos, conferencia, conversa, estado, gasto, ideias, orcamento, pedido

GH = "gh"
HOOK = ".claude/hooks/bloquear_merge.py"
NEGA_MERGE = "Bash(gh pr merge *)"
# O que a sessão do agente carrega de .claude: ajustes, scripts dos hooks e instruções.
CARREGADOS = (".claude/settings.json", ".claude/hooks", ".claude/rules", ".claude/CLAUDE.md")
# Enviar e abrir a PR é do painel, só depois da revisão aprovada.
SO_DO_PAINEL = ["Bash(git push *)", "Bash(gh pr create *)", "Bash(python3 painel/rotina.py pr *)"]
VEZ_DO_MERGE = "revisar e fazer o merge da PR"
VEZ_DA_REVISAO = "decidir sobre a revisão"
# O que só guarda texto (tipo "lista" ou "ideia"), o que remove uma tarefa do Backlog ("remover") e o que
# desfaz uma entrega ("desfazer") não são entrega.
VEZ_AO_GUARDAR = {"lista": "fazer o merge da PR da lista",
                  "ideia": "fazer o merge da PR da ideia",
                  "desfazer": "fazer o merge da PR que desfaz a entrega",
                  "remover": "fazer o merge da PR que remove a tarefa"}
VEZ_DA_RECUSA = "ver no painel por que a revisão não passou"
VEZ_DO_BLOQUEIO = "ver no painel por que a Segurança não liberou a PR"
VEZES = (VEZ_DO_MERGE, VEZ_DA_REVISAO, VEZ_DA_RECUSA, VEZ_DO_BLOQUEIO, *VEZ_AO_GUARDAR.values())
RODANDO = ("construindo", "cancelando")
PARADAS = ("falhou", "cancelada", "interrompida", "reprovado", "bloqueado", "pausada")
BASICOS = ("id", "situacao", "pedido", "texto", "motivo", "etapa", "branch", "pr", "lista")
# O que o Tentar de novo precisa saber: próximo passo, commit antes dele, última reprovação,
# correções automáticas que restam, o sinal da entrega que esta construção marcou na lista e se a
# abertura da PR já foi tentada alguma vez.
NOVOS = {"passo": "construtor", "base": "", "parecer": "", "correcoes": 1, "marcada": "", "tentativas": 0,
         "pr_tentada": False, "tipo": "", "fabrica": [],
         "item": "",  # o item do Backlog que o painel marca como feito dentro da PR
         "marco": "",  # a seção do Backlog de cada tarefa sendo removida, uma por linha, como o texto
         "imagens": [],  # anexadas ao pedido: o Construtor e o Revisor as recebem
         "resposta": None,  # o que o Revisor respondeu, quando o painel parou na revisão
         "seguranca": None,  # o que a conferência de segurança decidiu (nunca o texto do agente)
         "nao_desfeito": False,  # commits barrados ficaram: a branch já tinha sido enviada
         "orcamento": 0.0,  # US$ em que o pedido pausa; fixado quando o pedido começa
         "orcamento_passo": 0.0,  # quanto o Continuar acrescenta
         "registro": ""}  # liga o gasto ao pedido, do planejamento à última tentativa
CAMPOS = (*BASICOS, *NOVOS)
SILENCIO = 600  # segundos sem sinal do agente até avisar; nada é cancelado sozinho
FOLGA = 5       # segundos para ler o que sobrou depois que o agente saiu
NOMES = {"construtor": "Construtor", "revisor": "Revisor", "seguranca": "Segurança"}

trava = threading.RLock()     # protege a construção em memória
preparo = threading.Lock()    # um Construir ou Encerrar por vez
atual = None                  # a construção em andamento nesta execução do painel


class Parou(Exception):
    """A pessoa cancelou ou o painel foi desligado."""


class Falhou(Exception):
    pass


class Reprovada(Exception):
    pass


class Bloqueada(Exception):
    """A Segurança não liberou: leva o registro da conferência."""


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
            return {**{k: atual[k] for k in CAMPOS}, "silencio": silencio(atual)}
        o = guardada()
    if not o:
        return None
    if o["situacao"] in RODANDO:
        o.update(situacao="interrompida", motivo="O painel foi desligado durante a construção. O que foi feito "
                                                 "continua no computador e nada será retomado sozinho.")
    return {**o, "silencio": None}


def silencio(o):
    """Agente rodando sem dar sinal há tempo demais; só avisa."""
    if o["situacao"] != "construindo" or not o["processo"]:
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
        avanco = estado.sem_desfeitas(estado.semear(e)["avanco"])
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
    """O que o bloqueio recusa nunca é liberado pelo painel."""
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


def so_le(nome):
    """A Segurança só lê: é a única que não recebe permissão total."""
    return nome == "seguranca"


def ajustes_da_sessao(copia, nome):
    hook = f"{shlex.quote(sys.executable)} {shlex.quote(str(copia))}"
    permissoes = {"deny": [NEGA_MERGE, *SO_DO_PAINEL]}
    if so_le(nome):
        permissoes["disableBypassPermissionsMode"] = "disable"
    return json.dumps({
        "permissions": permissoes,
        "hooks": {"PreToolUse": [{"matcher": "Bash|mcp__.*", "hooks": [{"type": "command", "command": hook}]}]}})


# --- agentes ---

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
            "--permission-prompts=host", "--permission-prompt-tool=stdio",
            f"--permission-mode={'manual' if so_le(nome) else 'bypassPermissions'}",
            "--setting-sources=project", f"--settings={ajustes_da_sessao(o['copia'], nome)}",
            f"--model={a['modelo']}", f"--tools={a['ferramentas']}", "--strict-mcp-config",
            "--disable-slash-commands", "--no-session-persistence", "--include-partial-messages",
            f"--append-system-prompt={a['sistema']}\n\nVocê foi acionado pelo painel. Rode tudo em primeiro plano."]


def ambiente():
    # Nada fica rodando em segundo plano depois de o agente sair.
    return {**pedido.ambiente(), "CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1"}


def visivel(texto):
    """Caracteres invisíveis aparecem escritos: a pessoa vê exatamente o que está escrito."""
    return "".join(c if c in "\n\t" or not unicodedata.category(c).startswith(("C", "Zl", "Zp"))
                   else f"\\u{ord(c):04x}" for c in texto)


def escrever(processo, o, mensagem):
    with o["escrita"]:
        processo.stdin.write(json.dumps(mensagem, ensure_ascii=False) + "\n")
        processo.stdin.flush()


def responder_ao_claude(processo, o, pedido_id, resposta):
    escrever(processo, o, {"type": "control_response",
                           "response": {"subtype": "success", "request_id": pedido_id, "response": resposta}})


def controle(processo, o, nome, mensagem):
    """Um pedido do Claude ao painel. Ninguém é perguntado: o que ainda pedir permissão é liberado,
    menos o que o bloqueio recusa e qualquer coisa da Segurança."""
    pedido_id, r = mensagem.get("request_id"), mensagem.get("request") or {}
    if r.get("subtype") != "can_use_tool":
        escrever(processo, o, {"type": "control_response", "response": {
            "subtype": "error", "request_id": pedido_id, "error": "não atendido pelo painel"}})
        return
    ferramenta, entrada = r.get("tool_name"), r.get("input")
    if so_le(nome):
        resposta = {"behavior": "deny", "message": "A Segurança só lê o projeto."}
    elif not isinstance(ferramenta, str) or not isinstance(entrada, dict) or bloqueado(o, ferramenta, entrada):
        resposta = {"behavior": "deny",
                    "message": "Pandorinha bloqueou: merge, envio à main ou pedido que não dá para conferir."}
    else:
        resposta = {"behavior": "allow", "updatedInput": entrada}
    responder_ao_claude(processo, o, pedido_id, resposta)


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


def tarefa_unica(nome):
    """A Segurança não registra tarefas: o gasto dela é da que o painel abriu para ela."""
    return gasto.nome_da_tarefa(nome, 1) if so_le(nome) else None


def rodar_agente(o, nome, entrada):
    """Uma sessão do agente. Devolve a resposta final; qualquer outro fim é falha."""
    conferir_parada(o)
    ja = orcamento.gasto_do_pedido(o["registro"])
    if orcamento.estourou(ja, o["orcamento"]):  # o passo anterior já levou ao limite
        o["parar"], o["gasto_ao_pausar"] = "pausada", ja
        raise Parou
    try:
        conferir_travas()
        pedido.conferir_assinatura()
    except Recusado as motivo:
        raise Falhou(str(motivo))
    if not so_le(nome):  # a Segurança confere só o que seria entregue
        try:
            entrada = anexos.conteudo(entrada, o["imagens"])
        except anexos.Recusada as motivo:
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
            medidor = gasto.Medidor(o["registro"], o["pedido"], nome, tarefa_unica(nome))
            try:
                escrever(processo, o, {"type": "user", "message": {"role": "user", "content": entrada},
                                       "parent_tool_use_id": None, "session_id": ""})
                for linha in linhas_do_agente(o, processo):
                    try:
                        m = json.loads(linha)
                        tipo = m.get("type")
                    except (ValueError, AttributeError):
                        continue
                    medidor.ler(m)
                    if tipo == "assistant" and not o["parar"] and orcamento.estourou(ja + medidor.custo_agora(), o["orcamento"]):
                        o["parar"] = "pausada"
                        o["gasto_ao_pausar"] = ja + medidor.custo_agora()
                        matar_tudo(processo)
                        break
                    if tipo == "control_request":
                        controle(processo, o, nome, m)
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
                medidor.terminar()  # falha, cancelamento e desligamento também contam
                with trava:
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
        raise Falhou("O Construtor terminou sem salvar nenhuma mudança (um bloqueio pode ser o motivo).")
    anotar(o, passo="revisor", base="")


def marcar_item(o):
    """Marca no marcos.md o item do Backlog deste pedido, num commit só disso: a revisão e a PR o incluem.
    Repetir não muda nada."""
    if not o["item"] or o["tipo"]:
        return
    conferir_branch(o)
    arquivo = estado.RAIZ / "marcos.md"
    linhas = arquivo.read_bytes().decode().split("\n")
    for n, _, feito, nome in ideias.itens(linhas):
        if nome == o["item"]:
            if not feito:
                linhas[n] = linhas[n].replace("[ ]", "[x]", 1)
                arquivo.write_bytes("\n".join(linhas).encode())
                git("commit", "-m", f"Marca como feito: {o['item']}", "--", "marcos.md")
            return
    raise Falhou(f"Não achei o item \"{o['item']}\" no marcos.md para marcar como feito.")


def anotar_ideia(o):
    """A ideia entra no Backlog como a pessoa escreveu: quem escreve é o painel, não um agente.
    Repetir não muda nada."""
    arquivo = estado.RAIZ / "marcos.md"
    texto = arquivo.read_bytes().decode()
    if not set(o["texto"].split("\n")) <= ideias.marcas(texto.split("\n")).keys():
        arquivo.write_bytes(ideias.com_ideia(texto, o["texto"]).encode())
    if git("status", "--porcelain", "--", "marcos.md"):
        git("commit", "-m", f"Guarda no Backlog: {o['texto'].splitlines()[0][:60]}", "--", "marcos.md")
    conferir_branch(o)
    anotar(o, passo="revisor")


def removidas(o):
    """(seção, nome) de cada tarefa que está sendo removida."""
    return list(zip(o["marco"].split("\n"), o["texto"].split("\n")))


def sem_removidas(texto, o):
    """O marcos.md sem todas as tarefas escolhidas; None se alguma não estiver lá."""
    for marco, nome in removidas(o):
        novo = ideias.sem_item(texto, marco, nome)
        if novo == texto:
            return None
        texto = novo
    return texto


def anotar_remocao(o):
    """Tira do marcos.md só as tarefas escolhidas: quem escreve é o painel, não um agente.
    Repetir não muda nada."""
    arquivo = estado.RAIZ / "marcos.md"
    texto = arquivo.read_bytes().decode()
    # Só tira com o arquivo ainda como na main: repetir não leva outra tarefa de mesmo nome.
    if texto.strip() == git("show", f"{git('merge-base', 'main', 'HEAD')}:marcos.md"):
        novo = sem_removidas(texto, o)
        if novo is None:
            raise Falhou("Não achei no marcos.md tudo o que era para remover: nada foi removido.")
        arquivo.write_bytes(novo.encode())
    if git("status", "--porcelain", "--", "marcos.md"):
        quantas = len(removidas(o))
        resumo = o["texto"][:60] if quantas == 1 else f"{quantas} tarefas"
        git("commit", "-m", f"Remove do Backlog: {resumo}", "--", "marcos.md")
    conferir_branch(o)
    anotar(o, passo="revisor")


def primeira_linha(texto):
    return next((x for x in texto.splitlines() if x.strip()), "").strip(" #*`_>")


def sem_acentos(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto) if not unicodedata.combining(c))


def reprova(texto):
    """Veto: sinal de reprovação em qualquer linha para a PR, mesmo com o parecer positivo."""
    texto = sem_acentos(texto)
    return bool(re.search(r"MUDANCAS", texto) or re.search(
        r"\b(reprov|rejeit)\w*|\baprovacao[\s*_`]+negada"
        r"|\b(nao|nunca)\b([\s*_`\"'“”]+\w+){0,3}?[\s*_`\"'“”]+aprov"
        r"|\bmudancas?[\s*_`]+necessari"
        r"|^[ #>*_`]*mudancas?[ *_`.!:]*$",
        texto, re.IGNORECASE | re.MULTILINE))


def revisar(o, entrada):
    """(aprovado, commit revisado, resposta do revisor).
    Quem decide é o parecer registrado para este commit; o texto livre não precisa confirmar, só pode vetar."""
    commit = conferir_branch(o)
    estado.gravar("limpar-parecer", [])  # também apaga o resultado: o de antes não confirma nada
    texto = rodar_agente(o, "revisor", entrada)
    if conferir_branch(o) != commit:
        raise Falhou("O projeto mudou durante a revisão.")
    e = json.loads(estado.ARQUIVO.read_text())
    p = e.get("parecer") or {}
    resultado = e["agentes"]["revisor"]["resultado"]
    reprovou = reprova(texto) or reprova(resultado)
    if p.get("commit") == commit:
        if p.get("pode") is True and not reprovou:
            return True, commit, texto
        if p.get("pode") is False:
            return False, commit, texto
    resposta = texto
    if reprova(resultado) and not reprova(texto):  # a divergência está no resultado: mostra também
        resposta = f"{texto}\n\nResultado registrado:\n{resultado}".strip()
    anotar(o, resposta=visivel(resposta))
    if p.get("commit") != commit:
        raise Falhou("O Revisor terminou sem registrar o parecer deste commit.")
    raise Falhou("O parecer do Revisor está contraditório: não é seguro abrir a PR.")


def conferir_guardado(o, commit):
    """O que o painel confere sozinho, além do Revisor, antes de abrir a PR do que só guarda texto."""
    mudancas = [x.split("\t") for x in git("-c", "core.quotepath=false", "diff", "--name-status", "--no-renames",
                                           f"main...{commit}").splitlines()]
    if o["tipo"] == "lista":
        if (len(mudancas) != 1 or mudancas[0][0] != "A"
                or not re.fullmatch(r"entregas/[^/]+\.md", mudancas[0][1])):
            return "A mudança não é só um arquivo novo de lista em entregas/."
        if git("show", f"{commit}:{mudancas[0][1]}").strip() != o["texto"].strip():
            return "A lista guardada não é idêntica à aprovada."
    elif o["tipo"] == "remover":
        antes = git("show", f"{git('merge-base', 'main', commit)}:marcos.md")
        esperado = sem_removidas(antes, o)
        if (mudancas != [["M", "marcos.md"]] or esperado is None
                or git("show", f"{commit}:marcos.md") != esperado.strip()):
            return "A mudança não é só a retirada do que foi escolhido no Backlog."
    else:
        antes = git("show", f"{git('merge-base', 'main', commit)}:marcos.md")
        if (mudancas != [["M", "marcos.md"]]
                or git("show", f"{commit}:marcos.md") != ideias.com_ideia(antes, o["texto"]).strip()):
            return "A mudança não é só a ideia nova na seção Ideias do Backlog."
    return ""


def revisar_guardado(o, entrada):
    """Como no terminal, sem visual nem parecer para a pessoa: vale a primeira linha da resposta."""
    commit = conferir_branch(o)
    estado.gravar("limpar-parecer", [])
    texto = rodar_agente(o, "revisor", entrada)
    if conferir_branch(o) != commit:
        raise Falhou("O projeto mudou durante a revisão.")
    linha = primeira_linha(texto)
    if linha.startswith("MUDANCAS"):
        return False, commit, texto
    if not linha.startswith("APROVADO"):
        raise Falhou("O Revisor terminou sem dizer APROVADO ou MUDANCAS.")
    problema = conferir_guardado(o, commit)
    return not problema, commit, problema or texto


def registro_de_seguranca():
    return json.loads(estado.ARQUIVO.read_text())["seguranca"]


def conferir_seguranca(o, commit):
    """Depois do Revisor: só segue com a Segurança liberando exatamente este commit."""
    anotar(o, seguranca=None)
    if conferir_branch(o) != commit:
        raise Bloqueada(conferencia.registro("mudou", "Algo mudou depois da revisão.", commit))
    estado.gravar("seguranca", ["preparar"])
    r = registro_de_seguranca()
    if r["situacao"] == "pendente":
        plano = "" if o["tipo"] else f"\n\nPlano aprovado:\n{o['texto']}"
        try:
            texto = rodar_agente(o, "seguranca", f"Confira a segurança do que está em:\n{estado.arquivo_conferido()}{plano}")
        except Falhou:  # o detalhe da falha pode trazer o que foi lido: não é mostrado
            estado.gravar("seguranca", ["registrar", "SEGURANCA: INCOMPLETA"])
            r = {**registro_de_seguranca(), "motivo": "A Segurança não terminou a conferência."}
        else:
            estado.gravar("seguranca", ["registrar", texto or "SEGURANCA: INCOMPLETA"])
            r = registro_de_seguranca()
    if r["situacao"] not in conferencia.LIBERAM:
        raise Bloqueada(r)
    anotar(o, seguranca=r)


def avisos_de_seguranca(o):
    return [f"{a['motivo']} Onde: {a['onde']}" for a in (o["seguranca"] or {}).get("achados", [])]


def titulo_e_corpo(o):
    titulo, corpo = descricao_da_pr(o)
    avisos = avisos_de_seguranca(o)
    if avisos:
        corpo += "\n\n## ATENÇÃO: avisos de segurança\n" + "\n".join(f"- {a}" for a in avisos)
    return titulo, corpo


def descricao_da_pr(o):
    resumo = o["pedido"].strip().splitlines()[0][:60]
    if o["tipo"] == "desfazer":
        mudou = json.loads(estado.ARQUIVO.read_text())["parecer"]["mudou"]
        return o["pedido"].strip().splitlines()[0][:70], f"## O que mudou\n{mudou}\n\n{o['texto']}"
    if o["tipo"] == "lista":
        return (f"Lista: {resumo}", "Só guarda a lista de entregas aprovada no painel. Nada foi construído."
                                    f"\n\n{o['texto']}")
    if o["tipo"] == "ideia":
        novas = o["texto"].split("\n")
        if len(novas) == 1:
            return f"Ideia: {resumo}", f"Só guarda a ideia no Backlog. Nada foi construído.\n\n{o['texto']}"
        return (f"Ideias: {len(novas)} tarefas para o Backlog",
                "Só guarda as ideias no Backlog. Nada foi construído.\n\n" + "\n".join(f"- {x}" for x in novas))
    if o["tipo"] == "remover":
        nomes = o["texto"].split("\n")
        if len(nomes) > 1:
            return (f"Remover do Backlog: {len(nomes)} tarefas",
                    "Só tira estas tarefas do Backlog. Nada foi construído.\n\n" + "\n".join(f"- {x}" for x in nomes))
        return (f"Remover do Backlog: {resumo}",
                f"Só tira esta tarefa do Backlog. Nada foi construído.\n\n{o['texto']}")
    mudou = json.loads(estado.ARQUIVO.read_text())["parecer"]["mudou"]
    return (o["pedido"].strip().splitlines()[0][:70],
            f"## O que mudou\n{mudou}\n\n## Plano aprovado no painel\n{o['texto']}")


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
    if not o["branch"].startswith("pandorinha/"):
        raise Falhou("O que seria enviado não é o que foi revisado.")
    r = conferencia.revalidar(estado.RAIZ, o["seguranca"])
    if git("branch", "--show-current") != o["branch"] or r["situacao"] not in conferencia.LIBERAM \
            or r["commit"] != commit:
        if r["situacao"] in conferencia.LIBERAM:
            r = conferencia.registro("mudou", "Algo mudou depois da conferência.", commit)
        o["etapa"] = "seguranca"  # nada foi enviado
        raise Bloqueada(r)
    existente = pr_da_branch(o["branch"]) if o["tentativas"] else ""
    git("push", "-u", "origin", "HEAD")
    if existente:
        o["pr"] = existente
    else:
        titulo, corpo = titulo_e_corpo(o)
        anotar(o, pr_tentada=True)  # antes: a resposta pode se perder com a PR já criada
        r = subprocess.run([GH, "pr", "create", "--base=main", f"--title={titulo}", f"--body={corpo}"],
                           cwd=estado.RAIZ, capture_output=True, text=True, timeout=120)
        achado = re.search(estado.PR, r.stdout)
        if r.returncode or not achado:
            raise Falhou(f"A branch foi enviada, mas a PR não foi aberta: {(r.stderr or r.stdout).strip()[-300:]}")
        o["pr"] = achado[0]
    if o["tipo"]:  # não é entrega
        o["fabrica"] = estado.arquivos_da_fabrica(commit)
        return
    gasto.ligar_entrega(o["registro"], o["pr"])
    estado.gravar("entrega", [o["pr"], commit])
    if (json.loads(estado.ARQUIVO.read_text()).get("entrega") or {}).get("pr") != o["pr"]:
        raise Falhou(f"A PR foi aberta ({o['pr']}), mas não consegui registrá-la.")


def pedidos_aos_agentes(o):
    """(o que o Construtor recebe, o que o Revisor recebe)."""
    if o["tipo"] == "desfazer":  # a volta já vem pronta do painel: o Construtor não é acionado
        return "", (f"Plano aprovado:\n{o['texto']}\n\nRevise a branch atual ({o['branch']}). Pronto quando: o diff "
                    "desfaz só o que aquela entrega mudou. Este pedido não autoriza enfraquecer revisão, "
                    "segurança, permissões ou bloqueio de merge: se a volta fizer isso, é MUDANCAS.")
    na_branch = (f"Você já está na branch {o['branch']}, criada a partir da main: não crie nem troque de branch. "
                 "Não envie e não abra PR: o painel faz isso depois da revisão.")
    if o["tipo"] == "lista":
        return (f"Guarde esta lista de entregas, aprovada pela pessoa. {na_branch}\n\n"
                f"Lista aprovada:\n{o['texto']}",
                f"Confira a lista guardada na branch atual ({o['branch']}).\n\nLista aprovada:\n{o['texto']}")
    if o["tipo"] == "ideia":  # quem escreve é o painel: o Construtor não é acionado
        return "", f"Confira a ideia guardada no Backlog na branch atual ({o['branch']}).\n\nIdeia (uma por linha, se forem várias):\n{o['pedido']}"
    if o["tipo"] == "remover":  # quem escreve é o painel: o Construtor não é acionado
        escolhidas = "\n\n".join(f"Seção: {marco}\nTarefa:\n{nome}" for marco, nome in removidas(o))
        quais = "a tarefa removida" if len(removidas(o)) == 1 else "as tarefas removidas"
        return "", f"Confira {quais} do Backlog na branch atual ({o['branch']}).\n\n{escolhidas}"
    plano = f"Plano aprovado:\n{o['texto']}\n\nPedido:\n{o['pedido']}"
    construir = (f"{plano}\n\nImplemente o plano na branch atual ({o['branch']}) e faça commit. "
                 "Não envie e não abra PR: o painel faz isso depois da revisão.")
    revisao = f"{plano}\n\nRevise a branch atual ({o['branch']})."
    if o["item"]:
        revisao += (f"\nO painel marca o item do Backlog \"{o['item']}\" como feito no marcos.md, num commit "
                    "próprio: isso faz parte da entrega.")
    return construir, revisao


def trabalhar(o):
    construir, revisao = pedidos_aos_agentes(o)
    if o["tentativas"]:
        aviso = ("Esta é uma nova tentativa: confira o que já foi feito na branch (commits e mudanças "
                 "não salvas), aproveite e salve o que faz parte do plano. Não descarte nada.")
        # Ao guardar, o texto a copiar fica por último: o aviso não pode parecer parte dele.
        construir = f"{aviso}\n\n{construir}" if o["tipo"] else f"{construir}\n\n{aviso}"
    fim, motivo = "falhou", ""
    o["resposta"] = None  # a de uma parada anterior não vale nesta tentativa
    try:
        registrar(o)
        if not o["tentativas"]:  # no Tentar de novo a branch já está pronta
            # A do desfazer já nasce com o commit da volta.
            git("switch", *([] if o["tipo"] == "desfazer" else ["-c"]), o["branch"])
        while True:
            if o["tipo"] == "ideia":
                anotar_ideia(o)
            elif o["tipo"] == "remover":
                anotar_remocao(o)
            elif o["passo"] == "construtor":
                correcao = f"\n\nA revisão reprovou. Corrija estes apontamentos:\n{o['parecer']}" if o["parecer"] else ""
                if (o["seguranca"] or {}).get("situacao") == "bloqueado":
                    commits = ("os commits anteriores NÃO foram desfeitos, porque a branch já tinha sido enviada"
                               if o["nao_desfeito"] else
                               "os commits anteriores foram desfeitos, os arquivos continuam")
                    correcao += (f"\n\nA Segurança bloqueou a PR. Corrija e salve de novo ({commits}):\n"
                                 f"{conferencia.resumo(o['seguranca'])}")
                construir_etapa(o, correcao.strip() + "\n\n" + construir if o["tipo"] and correcao
                                else construir + correcao)
            anterior = f"\nNova rodada. Na anterior foi pedido:\n{o['parecer']}" if o["parecer"] else ""
            if o["tipo"] == "desfazer" and conferir_branch(o) != o["base"]:
                raise Falhou("A branch já não é só a volta preparada pelo painel.")
            marcar_item(o)
            so_texto = o["tipo"] in ("lista", "ideia", "remover")
            aprovado, commit, parecer = (revisar_guardado if so_texto else revisar)(o, revisao + anterior)
            if aprovado:
                break
            repetir = o["correcoes"] > 0
            anotar(o, parecer=parecer, passo="construtor", correcoes=0)
            if not repetir:
                raise Reprovada(parecer)
        conferir_seguranca(o, commit)
        abrir_pr(o, commit)
        fim = "entregue"
    except Parou:
        fim, motivo = o["parar"], "Construção interrompida a seu pedido. Nada do que foi feito foi apagado."
        if fim == "pausada":
            motivo = pausa(o)
    except Bloqueada as erro:
        r = erro.args[0]
        # Problema grave pede correção; o resto, só nova revisão e nova conferência.
        o.update(seguranca=r, parecer="", correcoes=0,
                 passo="construtor" if r["situacao"] == "bloqueado" else "revisor")
        fim, motivo = "bloqueado", conferencia.resumo(r)
    except Reprovada as erro:
        vezes = "a volta da entrega" if o["tipo"] == "desfazer" else "a remoção do Backlog" if o["tipo"] == "remover" else "a ideia guardada" if o["tipo"] else "de novo" if o["tentativas"] else "duas vezes"
        sobre_a_pr = ("A abertura da PR já foi tentada antes: confira no GitHub se ela existe."
                      if o["pr_tentada"] else "Nenhuma PR foi aberta.")
        fim, motivo = "reprovado", f"O Revisor reprovou {vezes}. {sobre_a_pr}\n{erro}"
    except (Exception, SystemExit) as erro:  # nenhuma falha pode deixar o painel "construindo" para sempre
        motivo = str(erro) or type(erro).__name__
        if o["parar"]:
            fim, motivo = o["parar"], "Construção interrompida a seu pedido. Nada do que foi feito foi apagado."
            if fim == "pausada":
                motivo = pausa(o)
    finally:
        finalizar(o, fim, motivo)


def pausa(o):
    """O pedido chegou ao orçamento: guarda o estouro para a aba Consumo e explica a pausa."""
    gasto_agora = max(o.get("gasto_ao_pausar", 0.0), orcamento.gasto_do_pedido(o["registro"]))
    with contextlib.suppress(OSError, ValueError):
        orcamento.anotar_estouro(o["registro"], o["pedido"], gasto_agora, o["orcamento"])
    dolar = lambda v: f"US$ {v:.2f}".replace(".", ",")
    return (f"Pausado: chegou ao orçamento (gasto {dolar(gasto_agora)} / orçamento {dolar(o['orcamento'])}). "
            "Nada do que foi feito foi apagado. Continuar libera mais um orçamento; Encerrar para por aqui.")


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
            estado.gravar("aguardar", [VEZ_AO_GUARDAR.get(o["tipo"], VEZ_DO_MERGE)])
        elif fim == "reprovado":
            estado.gravar("aguardar", [VEZ_DA_RECUSA if o["tipo"] else VEZ_DA_REVISAO])
        elif fim == "bloqueado":
            estado.gravar("aguardar", [VEZ_DO_BLOQUEIO])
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
        contar_o_fim(o)


def contar_o_fim(o):
    """Como terminou, na conversa: o parecer (com antes e depois) ou o motivo da parada."""
    extra = {"obra": {k: o[k] for k in ("situacao", "tipo", "tentativas", "seguranca", "pr")}}
    if o["tipo"] in ("", "desfazer") and o["situacao"] in ("entregue", "reprovado"):
        try:
            e = json.loads(estado.ARQUIVO.read_text())
            if e.get("parecer"):
                extra.update(parecer=e["parecer"], visual=e.get("visual"))
        except (OSError, ValueError):
            pass
    # Na entrega e no bloqueio os detalhes ficam no que a tela mostra junto dos botões.
    conversa.dizer("pandorinha", "" if o["situacao"] in ("entregue", "bloqueado") else o["motivo"], **extra)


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
    with contextlib.suppress(OSError, ValueError, KeyError):
        conversa.andamento(json.loads(estado.ARQUIVO.read_text())["pedido"])
    estado.gravar("liberar", [])  # o plano já chegou à pessoa
    if o["tipo"]:  # sem entrega de lista
        estado.gravar("resultado", ["planejador", o["texto"]])
        return
    if o["lista"]:
        estado.gravar("proxima", [o["lista"]["lista"]])
        alvo = json.loads(estado.ARQUIVO.read_text()).get("alvo")
        if alvo != o["lista"]:
            raise Falhou("Não consegui registrar a entrega da lista.")
        sinal = secrets.token_hex(8)
        anotar(o, marcada=sinal)  # antes de marcar: desligar no meio não deixa marca sem dono
        estado.gravar("comecar-entrega", [sinal])
    estado.gravar("resultado", ["planejador", o["texto"]])


def preparar_projeto():
    """O que se exige antes de qualquer começo: assinatura, travas e a main em dia, sem nada a perder."""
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
    except (Falhou, OSError, subprocess.SubprocessError) as erro:
        raise Recusado(f"Não comecei: {erro}")
    conferir_travas()  # de novo, já com a main atualizada


def equipe():
    """Instruções dos agentes e a cópia do bloqueio."""
    agentes = {nome: instrucoes(nome) for nome in NOMES}
    return (agentes, *copiar_travas())


def comecar_a_trabalhar(o):
    global atual
    with trava:
        atual = o
        o["thread"].start()


def construir(ident, lista=None):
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
        lista = plano["entrega"] or lista  # plano vindo do Começar já diz qual entrega é
        preparar_projeto()
        try:
            if lista is not None:
                if not isinstance(lista, dict):
                    raise Recusado("Entrega de lista inválida.")
                lista = conferir_entrega(lista)
            agentes, copia, modulo = equipe()
            for nome in plano["imagens"]:
                anexos.ler(nome)
        except (Falhou, anexos.Recusada, OSError, ValueError, KeyError, subprocess.SubprocessError) as erro:
            raise Recusado(f"Não comecei: {erro}")
        o = nova({**NOVOS, "imagens": plano["imagens"], "item": plano["item"], "pedido": plano["pedido"], "texto": plano["texto"], "etapa": "", "pr": "",
                  "lista": lista, "branch": f"pandorinha/painel-{secrets.token_hex(4)}",
                  "registro": plano["registro"]}, agentes, copia, modulo)
        with pedido.trava:
            if (pedido.aprovado() or {}).get("id") != ident:
                raise Recusado("Esse plano já não é o que está no painel.")
            guardar(o)
            pedido.arquivo_aprovado().unlink()
        conversa.dizer("eu", "Construir.")
        comecar_a_trabalhar(o)
    finally:
        preparo.release()


def volta_do_backlog(commit_do_merge):
    """Quando a volta esbarra no marcos.md: o texto que desfaz só o que a entrega fez nele, ou None se
    algo posterior depende dos mesmos trechos. Marcas de outros itens não contam."""
    def ler(commit):
        r = subprocess.run(["git", "show", f"{commit}:marcos.md"], cwd=estado.RAIZ, capture_output=True, timeout=120)
        return None if r.returncode else r.stdout.decode().split("\n")

    antes, entrega, agora = ler(f"{commit_do_merge}^1"), ler(commit_do_merge), ler("HEAD")
    if antes is None or entrega is None or agora is None:
        return None
    de_antes, da_entrega, de_agora = ideias.marcas(antes), ideias.marcas(entrega), ideias.marcas(agora)
    # A entrega só marcou itens: basta devolver essas marcas, mesmo com ideias novas coladas neles.
    if ideias.com_marcas(entrega, de_antes) == antes:
        voltam = {nome: feito for nome, feito in de_antes.items() if da_entrega.get(nome) != feito}
        return "\n".join(ideias.com_marcas(agora, voltam)) if voltam.keys() <= de_agora.keys() else None
    # Mudou mais que marcas: junta como o Git, igualando antes as marcas que a entrega não mexeu.
    alheias = {nome: feito for nome, feito in de_agora.items()
               if nome in de_antes and de_antes[nome] == da_entrega.get(nome)}
    with tempfile.TemporaryDirectory() as pasta:
        lados = [Path(pasta, nome) for nome in ("agora", "entrega", "antes")]
        for lado, linhas in zip(lados, (agora, ideias.com_marcas(entrega, alheias),
                                        ideias.com_marcas(antes, alheias))):
            lado.write_bytes("\n".join(linhas).encode())
        r = subprocess.run(["git", "merge-file", "-p", *map(str, lados)], capture_output=True, timeout=120)
    return None if r.returncode else r.stdout.decode()


def preparar_volta(branch, commit_do_merge):
    """Cria a branch com um commit que desfaz o merge e devolve esse commit. O projeto termina na main;
    se não der para desfazer com segurança, a branch não fica e o motivo é explicado."""
    git("switch", "-c", branch)
    commit = ""
    try:
        r = subprocess.run(["git", "revert", "--no-edit", "-m", "1", commit_do_merge], cwd=estado.RAIZ,
                           capture_output=True, text=True, timeout=120)
        if r.returncode:
            try:
                conflitos = git("diff", "--name-only", "--diff-filter=U").splitlines()
                if "marcos.md" in conflitos:
                    texto = volta_do_backlog(commit_do_merge)
                    if texto is not None:
                        (estado.RAIZ / "marcos.md").write_bytes(texto.encode())
                        git("add", "--", "marcos.md")
                        conflitos.remove("marcos.md")
                        if not conflitos:  # só o Backlog esbarrava: a volta está completa
                            git("commit", "--no-edit", "--cleanup=strip")
                            r.returncode = 0
            finally:
                if r.returncode:  # sem volta completa, nada fica pela metade
                    subprocess.run(["git", "revert", "--abort"], cwd=estado.RAIZ, capture_output=True, timeout=120)
        if r.returncode:
            if conflitos:
                raise Recusado("Não dá para desfazer com segurança: mudanças posteriores mexeram nos mesmos trechos "
                               f"({visivel(', '.join(conflitos))}). Nada foi criado.")
            raise Recusado("Não dá para desfazer: o Git não conseguiu preparar a volta (ela pode já ter sido "
                           "feita por fora). Nada foi criado.")
        try:
            conferir_ajustes()  # quem revisa carrega .claude da branch: as travas de lá não podem mudar
        except Recusado as motivo:
            raise Recusado(f"Não dá para desfazer com segurança por aqui: com a volta, {motivo}. Nada foi criado.")
        commit = git("rev-parse", "HEAD")
        return commit
    finally:
        git("switch", "main")
        if not commit:
            git("branch", "-D", branch)  # criada agora há pouco: não há nada da pessoa nela


def desfazer(numero):
    """Prepara a volta de uma entrega, que segue para a revisão, a Segurança e a PR.
    A main só muda com o merge da pessoa."""
    if not preparo.acquire(blocking=False):
        raise Recusado("Já estou preparando uma construção.")
    try:
        with pedido.trava:
            pedido.conferir_livre()
        preparar_projeto()
        copia = None
        try:
            entrega = next((x for x in ideias.construidos() if x["numero"] == numero), None)
            if not entrega or entrega["desfeita"]:
                raise Recusado("Essa entrega já foi desfeita ou não está em Construídos. Recarregue o painel.")
            agentes, copia, modulo = equipe()  # da main, antes de a volta existir
            branch = f"pandorinha/desfazer-pr{numero}-{secrets.token_hex(2)}"
            commit = preparar_volta(branch, ideias.commit_do_merge(numero))
        except (Recusado, Falhou, OSError, ValueError, KeyError, subprocess.SubprocessError) as erro:
            if copia:
                shutil.rmtree(copia.parent, ignore_errors=True)
            raise Recusado(str(erro))
        titulo = f"Desfazer: {entrega['titulo']}"
        texto = (f"Desfazer a entrega \"{entrega['titulo']}\" (PR #{numero}): sai só o que ela mudou, "
                 "mantendo o que entrou depois. Só vale após o merge da pessoa.")
        o = nova({**NOVOS, "tipo": "desfazer", "passo": "revisor", "base": commit, "correcoes": 0, "pedido": titulo,
                  "texto": texto, "etapa": "", "pr": "", "lista": None, "branch": branch,
                  "registro": secrets.token_hex(8)}, agentes, copia, modulo)
        with pedido.trava:
            pedido.conferir_livre()
            guardar(o)
        conversa.nova(titulo)
        comecar_a_trabalhar(o)
    finally:
        preparo.release()


def nome_curto(texto):
    simples = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    return "-".join(re.findall("[a-z0-9]+", simples)[:4])[:30] or "ideia"


def guardar_lista(ident):
    """Começa o que só guarda a lista aprovada."""
    if not preparo.acquire(blocking=False):
        raise Recusado("Já estou preparando uma construção.")
    try:
        def na_tela():
            item = pedido.na_tela(ident)
            if pedido.tipo_de(item["texto"]) != "lista":
                raise Recusado("Esse plano já não é o que está no painel.")
            if item["entrega"]:
                raise Recusado("Uma entrega de lista pede o plano normal: use Fazer de uma vez.")
            return item

        if arquivo().exists():
            raise Recusado("Há uma construção no painel. Encerre antes.")
        with pedido.trava:
            item = na_tela()
        preparar_projeto()
        try:
            agentes, copia, modulo = equipe()
        except (Falhou, OSError, ValueError, KeyError, subprocess.SubprocessError) as erro:
            raise Recusado(f"Não comecei: {erro}")
        o = nova({**NOVOS, "tipo": "lista", "correcoes": 0, "pedido": item["pedido"], "texto": item["texto"],
                  "etapa": "", "pr": "", "lista": item["entrega"], "item": item["item"], "registro": item["registro"],
                  "branch": f"pandorinha/lista-{nome_curto(item['pedido'])}-{secrets.token_hex(2)}"},
                 agentes, copia, modulo)
        with pedido.trava:
            if na_tela() is not item:
                raise Recusado("Esse plano já não é o que está no painel.")
            guardar(o)
            pedido.atual = None
            pedido.guardar_aberto()
        if item["imagens"]:  # a lista não guarda imagem
            anexos.apagar(item["imagens"])
            conversa.dizer("pandorinha", "As imagens valeram só para este planejamento e foram apagadas: "
                                         "não seguem com o que for guardado nem com o que vier depois.")
        conversa.dizer("eu", "Aprovo a lista.")
        comecar_a_trabalhar(o)
    finally:
        preparo.release()


def guardar_ideia(texto):
    """Guarda a ideia no Backlog sem planejar: segue para a revisão, a Segurança e a PR.
    Ela só aparece no Backlog depois do merge da pessoa."""
    if not preparo.acquire(blocking=False):
        raise Recusado("Já estou preparando uma construção.")
    try:
        novas = ideias.separar(pedido.conferir_texto(texto, "Escreva a ideia antes de guardar."))
        if not novas:
            raise Recusado("Escreva a ideia antes de guardar.")
        with pedido.trava:
            pedido.conferir_livre()
        preparar_projeto()
        try:
            marcos = (estado.RAIZ / "marcos.md").read_bytes().decode()
            existentes = ideias.marcas(marcos.split("\n"))
            novas = [x for x in novas if x not in existentes]
            if not novas:
                raise Recusado("Não guardei: já há um item igual no Backlog ou entre os já feitos.")
            agentes, copia, modulo = equipe()
        except (Falhou, OSError, ValueError, KeyError, subprocess.SubprocessError) as erro:
            raise Recusado(f"Não comecei: {erro}")
        ideia = "\n".join(novas)
        o = nova({**NOVOS, "tipo": "ideia", "registro": secrets.token_hex(8), "correcoes": 0, "pedido": ideia, "texto": ideia, "etapa": "", "pr": "",
                  "lista": None, "branch": f"pandorinha/ideia-{nome_curto(novas[0])}-{secrets.token_hex(2)}"},
                 agentes, copia, modulo)
        with pedido.trava:
            pedido.conferir_livre()
            guardar(o)
        conversa.nova(ideia)
        conversa.dizer("eu", "Guardar no Backlog.")
        comecar_a_trabalhar(o)
    finally:
        preparo.release()


def remover_itens(itens):
    """Tira tarefas pendentes do Backlog, todas numa só PR: segue para a revisão, a Segurança e a PR.
    Elas só somem do Backlog depois do merge da pessoa. Se faltar alguma, nada é removido."""
    try:
        escolhidas = list(dict.fromkeys((x["marco"], x["nome"]) for x in itens))
    except (KeyError, TypeError):
        escolhidas = []
    if not escolhidas or not all(isinstance(x, str) and "\n" not in x for par in escolhidas for x in par):
        raise Recusado("Não removi: não entendi o que remover. Recarregue o painel.")
    if not preparo.acquire(blocking=False):
        raise Recusado("Já estou preparando uma construção.")
    try:
        with pedido.trava:
            pedido.conferir_livre()
        preparar_projeto()
        try:
            marcos = (estado.RAIZ / "marcos.md").read_bytes().decode()
            pendentes = {(secao, x) for _, secao, feito, x in ideias.itens(marcos.split("\n")) if not feito}
            sumidas = [nome for marco, nome in escolhidas if (marco, nome) not in pendentes]
            if sumidas and len(escolhidas) == 1:
                raise Recusado("Não removi: esse item já não está no Backlog. Recarregue o painel.")
            if sumidas:
                faltam = ", ".join(f'"{x}"' for x in sumidas)
                raise Recusado(f"Não removi nada: já não está no Backlog: {faltam}. Recarregue o painel.")
            agentes, copia, modulo = equipe()
        except (Falhou, OSError, ValueError, KeyError, subprocess.SubprocessError) as erro:
            raise Recusado(f"Não comecei: {erro}")
        marcos_das_tarefas, nomes = ("\n".join(x) for x in zip(*escolhidas))
        o = nova({**NOVOS, "tipo": "remover", "registro": secrets.token_hex(8), "correcoes": 0, "marco": marcos_das_tarefas, "pedido": nomes, "texto": nomes,
                  "etapa": "", "pr": "", "lista": None,
                  "branch": f"pandorinha/retira-tarefa-{nome_curto(escolhidas[0][1])}-{secrets.token_hex(2)}"},
                 agentes, copia, modulo)
        with pedido.trava:
            pedido.conferir_livre()
            guardar(o)
        conversa.nova(nomes)
        conversa.dizer("eu", "Remover do Backlog.")
        comecar_a_trabalhar(o)
    finally:
        preparo.release()


def comecar(lista_id):
    """Pede o plano da próxima entrega de uma lista. Não marca nada: isso só ao construir."""
    if not preparo.acquire(blocking=False):
        raise Recusado("Já estou preparando uma construção.")
    try:
        with pedido.trava:
            pedido.conferir_livre()
        preparar_projeto()
        try:
            e = json.loads(estado.ARQUIVO.read_text()) if estado.ARQUIVO.exists() else estado.vazio()
            avanco = estado.conferir_avanco(estado.semear(e)["avanco"])
            listas = ideias.marcar(ideias.listas(), avanco)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
            raise Recusado("Não comecei: não consegui ler as listas de entregas e o avanço.")
        for lista, numero, r in estado.em_andamento(avanco):
            espera = (f"aguarda o merge confirmado de {r['pr']}" if r["pr"] else
                      "está em andamento sem PR (se foi abandonada, rode estado.py cancelar-entrega)")
            raise Recusado(f"Não comecei: uma entrega por vez. A entrega {numero} da lista {lista} {espera}.")
        lista = next((x for x in listas if x["id"] == lista_id), None)
        item = next((x for x in lista["entregas"] if x["situacao"] == "proxima"), None) if lista else None
        if not item:
            raise Recusado("Não comecei: não há entrega pendente nessa lista.")
        titulo = f"{lista['nome']}, entrega {item['numero']}: {item['nome']}"
        contexto = (f"{titulo}\nVocê ganha: {item['ganha']}\nPronta quando: {item['pronta']}\n\n"
                    "É uma entrega já dividida de uma lista: responda com o plano normal, sem lista.")
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            estado.gravar("novo", [titulo])  # confere os merges
        estado.gravar("liberar", [])  # quem planeja agora é o painel, não o terminal
        pedido.criar(titulo, "Pedido da pessoa:\n" + contexto, contexto=contexto,
                     entrega={"lista": lista["id"], "numero": item["numero"]}, aviso=saida.getvalue().strip())
    finally:
        preparo.release()


def nova(campos, agentes, copia, modulo):
    """Uma execução em memória; o id é novo, para uma tela antiga não agir sobre ela."""
    o = {**campos, "id": secrets.token_hex(8), "situacao": "construindo", "motivo": "", "parar": "",
         "processo": None, "inacabado": "", "sinal": 0, "escrita": threading.Lock(),
         "agentes": agentes, "copia": copia, "trava": modulo}
    if not o["orcamento"]:  # pedido novo; o em andamento e o retomado mantêm o seu
        o["orcamento"] = o["orcamento_passo"] = orcamento.valor()
    o["thread"] = threading.Thread(target=trabalhar, args=(o,), daemon=True)
    return o


def fechar_relogio(g):
    """Painel desligado à força pode ter deixado o relógio do agente aberto."""
    if g["etapa"] in NOMES and estado.ARQUIVO.exists():
        if json.loads(estado.ARQUIVO.read_text())["agentes"].get(g["etapa"], {}).get("desde"):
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
    """Continua a construção parada: mesmo plano, mesma branch, mesmas travas."""
    global atual
    if not preparo.acquire(blocking=False):
        raise Recusado("Já estou preparando uma construção.")
    copia = None
    try:
        s = situacao()
        if (not s or s["id"] != ident or s["situacao"] not in PARADAS or ident == "ilegivel"
                or (s["tipo"] and s["situacao"] == "reprovado")
                # A volta, a ideia e a remoção barradas não são "corrigidas": seriam outra coisa que não o confirmado.
                or (s["tipo"] in ("desfazer", "ideia", "remover") and (s["seguranca"] or {}).get("situacao") == "bloqueado")):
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
            for nome in g["imagens"]:
                anexos.ler(nome)
            if g["lista"] and not g["tipo"]:
                if g["marcada"]:  # sobrou de um painel desligado à força
                    soltar_entrega(g)
                    guardar(g)
                conferir_entrega(g["lista"])
            sujo = preparar_branch(g)
            barrado = g["seguranca"] or {}
            # Uma vez por bloqueio: numa nova tentativa, a correção já salva não pode ser desfeita.
            if barrado.get("situacao") == "bloqueado" and not barrado.get("refeito"):
                g["nao_desfeito"] = not conferencia.refazer(estado.RAIZ)  # o barrado não segue no histórico
                g["seguranca"] = {**barrado, "refeito": True}
            if sujo and g["tipo"] == "desfazer":
                raise Recusado("há mudanças não salvas na branch da volta")
            if sujo:
                g.update(passo="construtor")
        except (Recusado, Falhou, anexos.Recusada, OSError, ValueError, KeyError, subprocess.SubprocessError) as erro:
            if copia:
                shutil.rmtree(copia.parent, ignore_errors=True)
            raise Recusado(f"Não dá para tentar de novo: {str(erro).removeprefix('Não comecei: ').rstrip('.')}.")
        # A etapa "pr" é da tentativa anterior: se ficasse, a nova não poderia ser cancelada nem parada.
        etapa = "" if g["etapa"] == "pr" else g["etapa"]
        mais = g["orcamento_passo"] if g["situacao"] == "pausada" else 0.0
        o = nova({**g, "etapa": etapa, "tentativas": g["tentativas"] + 1,
                  "orcamento": g["orcamento"] + mais}, agentes, copia, modulo)
        with trava:
            guardar(o)
            atual = o
            conversa.dizer("eu", "Tentar de novo.")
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
        conversa.dizer("eu", "Cancelar a construção.")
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
                    if e["agentes"].get(nome, {}).get("desde"):
                        estado.gravar("interrompido", [nome])
                soltar_entrega(guardada())
            if e.get("aguardando") in VEZES:
                estado.gravar("liberar", [])
        arquivo().unlink()
        anexos.apagar()
        conversa.limpar()


def desligar():
    """Ao desligar o painel a construção para; o que foi feito fica, e nada é retomado."""
    with trava:
        o = atual
        if not o or not o["thread"].is_alive():
            return
        if o["etapa"] != "pr":
            o["parar"] = "desligado"
            matar_tudo(o["processo"])
    o["thread"].join(timeout=60)

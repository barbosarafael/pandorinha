#!/usr/bin/env python3
"""Pedido feito pelo painel: aciona o Claude só para planejar, sem poder alterar o projeto.
O pedido e o plano ficam só na memória do painel: descartar ou desligar o painel apaga.
Só o plano aprovado é guardado em painel/dados/ (fora do Git). Só o Construir (obra.py) o constrói."""
import json, os, secrets, signal, subprocess, threading
from pathlib import Path

import estado

CLAUDE = "claude"
LIMITE = 600  # segundos de planejamento antes de desistir
MAXIMO = 4000  # caracteres do pedido
PLANOS_DO_TERMINAL = ("aprovar o plano no terminal", "decidir sobre ideia fora do marco")
ASSINATURAS = ("pro", "max", "team")
# Qualquer uma destas pode trocar quem paga ou para onde o pedido vai.
VARIAVEIS = ("ANTHROPIC_", "CLAUDE_CODE_USE_", "CLAUDE_CODE_OAUTH", "CLAUDE_CODE_API")
GERENCIADAS = Path("/etc/claude-code")
AVISO = """Você foi acionado pelo painel, só para planejar.
Você só consegue ler o projeto: não há registro de tarefas nem de resultado no painel.
Nada será construído nem aprovado agora. Responda apenas com o plano (ou a lista) inteiro."""

trava = threading.Lock()
atual = None  # o pedido do painel ainda não aprovado; None quando não há
CAMPOS = ("id", "situacao", "pedido", "texto", "motivo")
# Marcas que o planejador põe no começo de uma linha.
CORRECAO = "Correção de algo já entregue"
BLOQUEIOS = (("Fora do marco atual", "Ideia fora do marco: aprovar pelo painel ainda não é possível."),
             ("Ideia grande", "Ideia grande: aprovar a lista pelo painel ainda não é possível."))


class Recusado(Exception):
    pass


def do_terminal():
    """O pedido que o terminal está planejando ou com plano esperando; None se não houver."""
    try:
        e = json.loads(estado.ARQUIVO.read_text()) if estado.ARQUIVO.exists() else estado.vazio()
        if e.get("aguardando") in PLANOS_DO_TERMINAL:
            motivo = "Há um plano do terminal esperando a sua decisão."
        elif e.get("planejando") or e["agentes"]["planejador"].get("desde"):
            motivo = "Há um pedido sendo planejado no terminal."
        else:
            return None
        return {"pedido": e.get("pedido", ""), "motivo": motivo}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"pedido": "", "motivo": "Não consegui ler o andamento do terminal."}


def traz(texto, marca):
    return any(linha.lstrip(" #>*-_").startswith(marca) for linha in texto.splitlines())


def bloqueio(texto):
    """Por que este plano não pode ser aprovado aqui; vazio se pode."""
    return next((aviso for marca, aviso in BLOQUEIOS if traz(texto, marca)), "")


def arquivo_aprovado():
    return estado.DADOS / "aprovado.json"


def arquivo_obra():
    """Existe enquanto há uma construção no painel."""
    return estado.DADOS / "obra.json"


def aprovado():
    """O plano aprovado guardado neste computador; None se não houver."""
    try:
        d = json.loads(arquivo_aprovado().read_text())
        return {"id": str(d["id"]), "situacao": "aprovado", "pedido": str(d["pedido"]),
                "texto": str(d["texto"]), "motivo": ""}
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError):
        # Ilegível não é livre: só some se a pessoa descartar.
        return {"id": "ilegivel", "situacao": "falhou", "pedido": "", "texto": "",
                "motivo": "Não consegui ler o plano aprovado guardado."}


def situacao():
    with trava:
        s = {k: atual[k] for k in CAMPOS} if atual else aprovado()
    if not s:
        terminal = do_terminal()
        if terminal:
            s = {"id": "terminal", "situacao": "terminal", "texto": "", **terminal}
        else:
            s = {"id": "", "situacao": "livre", "pedido": "", "texto": "", "motivo": ""}
    return {**s, "correcao": traz(s["texto"], CORRECAO), "bloqueio": bloqueio(s["texto"])}


def conferir_texto(texto, vazio):
    texto = texto.strip() if isinstance(texto, str) else ""
    if not texto:
        raise Recusado(vazio)
    if len(texto) > MAXIMO:
        raise Recusado(f"Texto grande demais: use até {MAXIMO} caracteres.")
    return texto


def pedir(texto):
    global atual
    texto = conferir_texto(texto, "Escreva o que você quer antes de pedir.")
    with trava:
        if atual:
            raise Recusado("Já há um pedido no painel. Descarte-o antes de pedir outro.")
        if arquivo_obra().exists():
            raise Recusado("Há uma construção no painel. Encerre antes de pedir outro.")
        if aprovado():
            raise Recusado("Há um plano aprovado guardado. Descarte a aprovação antes de pedir outro.")
        terminal = do_terminal()
        if terminal:
            raise Recusado(terminal["motivo"])
        atual = {"id": secrets.token_hex(8), "situacao": "planejando", "pedido": texto,
                 "texto": "", "motivo": "", "processo": None}
        item = atual
    iniciar(item, "Pedido da pessoa:\n" + texto)


def iniciar(item, entrada):
    threading.Thread(target=planejar, args=(item, entrada), daemon=True).start()


def na_tela(ident):
    """O plano que a pessoa está vendo; chamado com a trava. Tela antiga é recusada."""
    if not atual or atual["id"] != ident or atual["situacao"] != "pronto":
        raise Recusado("Esse plano já não é o que está no painel.")
    return atual


def ajustar(ident, texto):
    texto = conferir_texto(texto, "Escreva o que mudar antes de ajustar.")
    with trava:
        item = na_tela(ident)
        item.update(situacao="planejando", motivo="", processo=None)
        entrada = (f"Pedido da pessoa:\n{item['pedido']}\n\nPlano atual:\n{item['texto']}\n\n"
                   f"Ajuste pedido:\n{texto}\n\nResponda com o plano (ou a lista) inteiro, já ajustado.")
    iniciar(item, entrada)


def aprovar(ident):
    """Só registra o ok do plano exibido: não inicia nada nem mexe no placar."""
    global atual
    with trava:
        item = na_tela(ident)
        aviso = bloqueio(item["texto"])
        if aviso:
            raise Recusado(aviso)
        arquivo = arquivo_aprovado()
        arquivo.parent.mkdir(exist_ok=True)
        tmp = arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps({k: item[k] for k in ("id", "pedido", "texto")}, ensure_ascii=False))
        os.replace(tmp, arquivo)
        atual = None


def descartar(ident):
    """Encerra o que a pessoa está vendo; um botão de uma tela antiga não atinge um pedido novo."""
    global atual
    with trava:
        if atual and atual["id"] == ident:
            matar(atual["processo"])
            atual = None
            return
        guardado = None if atual else aprovado()
        if guardado and guardado["id"] == ident:
            arquivo_aprovado().unlink()
            return
        if atual or guardado or ident != "terminal":
            raise Recusado("Esse pedido já não está mais no painel.")
    # Só libera o registro: a sessão aberta no terminal não é encerrada daqui.
    estado.gravar("descartar-plano", [])


def encerrar():
    """Ao desligar o painel, nenhum planejamento continua consumindo."""
    global atual
    with trava:
        if atual:
            matar(atual["processo"])
            atual = None


def matar(processo):
    if processo and processo.poll() is None:
        try:
            os.killpg(processo.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass


def ambiente():
    # Marcas de uma sessão do Claude Code não passam adiante, caso o painel seja ligado de dentro dela.
    return {k: v for k, v in os.environ.items() if k != "CLAUDECODE" and not k.startswith("CLAUDE_CODE_")}


def arquivos_de_ajuste():
    pasta = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return [pasta / "settings.json", estado.RAIZ / ".claude" / "settings.json",
            estado.RAIZ / ".claude" / "settings.local.json", GERENCIADAS / "managed-settings.json",
            *sorted(GERENCIADAS.glob("managed-settings.d/*.json"))]


def conferir_assinatura():
    """Só segue com certeza de que o consumo é da assinatura; na dúvida, recusa com o motivo."""
    nomes = sorted(k for k in os.environ if k.startswith(VARIAVEIS))
    if nomes:
        raise Recusado("há variáveis que podem cobrar fora da assinatura: " + ", ".join(nomes))
    for arquivo in arquivos_de_ajuste():
        try:
            if not arquivo.exists():
                continue
            ajustes = json.loads(arquivo.read_text())
            variaveis = [k for k in ajustes.get("env", {}) if k.startswith(VARIAVEIS)]
            if "apiKeyHelper" in ajustes:
                variaveis.append("apiKeyHelper")
        except (OSError, ValueError, TypeError, AttributeError):
            raise Recusado(f"não consegui ler os ajustes do Claude em {arquivo}")
        if variaveis:
            raise Recusado(f"os ajustes em {arquivo} podem cobrar fora da assinatura: " + ", ".join(variaveis))
    try:
        r = subprocess.run([CLAUDE, "auth", "status", "--json"], cwd=estado.RAIZ, env=ambiente(),
                           stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30)
        d = json.loads(r.stdout)
        ok = (r.returncode == 0 and d["loggedIn"] is True and d["authMethod"] == "claude.ai"
              and d["apiProvider"] == "firstParty" and d["subscriptionType"] in ASSINATURAS
              and not d.get("apiKeySource"))
    except FileNotFoundError:
        raise Recusado("o Claude Code não foi encontrado neste computador")
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError):
        raise Recusado("não consegui confirmar como o Claude está conectado")
    if not ok:
        raise Recusado("o Claude não está conectado com uma assinatura (abra o Claude Code e use /login)")


def instrucoes():
    """As mesmas do planejador do terminal, sem o cabeçalho e sem o registro no painel."""
    texto = (estado.RAIZ / ".claude" / "agents" / "planejador.md").read_text()
    _, cabecalho, corpo = texto.split("---\n", 2)
    modelo = next((x.split(":", 1)[1].strip() for x in cabecalho.splitlines() if x.startswith("model:")), "sonnet")
    return modelo, corpo.split("## Registro no painel")[0].strip() + "\n\n" + AVISO


def comando():
    modelo, sistema = instrucoes()
    # Só ferramentas de leitura, sem conectores, e o que pediria permissão é negado.
    return [CLAUDE, "--print", "--output-format=json", f"--model={modelo}", "--tools=Read,Glob,Grep",
            "--strict-mcp-config", "--permission-mode=dontAsk", "--disable-slash-commands",
            "--no-session-persistence", f"--append-system-prompt={sistema}"]


def plano_da_resposta(saida, erros, codigo):
    try:
        d = json.loads(saida)
        texto, falhou = str(d.get("result") or "").strip(), d.get("is_error") or d.get("subtype") != "success"
    except (ValueError, AttributeError):
        texto, falhou = "", True
    if codigo == 0 and not falhou and texto:
        return texto
    detalhe = (texto or erros.strip() or "sem resposta")[-500:]
    raise Recusado("o Claude não entregou o plano: " + detalhe)


def planejar(item, entrada):
    try:
        conferir_assinatura()
        with trava:
            if atual is not item:  # descartado antes de começar
                return
            item["processo"] = processo = subprocess.Popen(
                comando(), cwd=estado.RAIZ, env=ambiente(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            saida, erros = processo.communicate(entrada, timeout=LIMITE)
        except subprocess.TimeoutExpired:
            matar(processo)
            processo.communicate()
            raise Recusado(f"o planejamento passou de {LIMITE // 60} minutos e foi encerrado")
        fim = {"situacao": "pronto", "texto": plano_da_resposta(saida, erros, processo.returncode)}
    except Recusado as motivo:
        fim = {"situacao": "falhou", "motivo": f"Sem plano: {motivo}."}
    except Exception as erro:  # nenhuma falha pode deixar o painel "planejando" para sempre
        matar(item["processo"])
        fim = {"situacao": "falhou", "motivo": f"Sem plano: {erro}."}
    with trava:
        if item["texto"]:  # era um ajuste
            if fim["situacao"] == "pronto":
                fim.update(id=secrets.token_hex(8), motivo="")  # plano novo: tela antiga não o aprova
            else:
                fim = {"situacao": "pronto", "motivo": f"Ajuste não aplicado, o plano anterior continua. {fim['motivo']}"}
        item.update(fim)

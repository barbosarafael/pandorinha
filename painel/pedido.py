#!/usr/bin/env python3
"""Pedido feito pelo painel: aciona o Claude só para planejar, sem poder alterar o projeto.
O pedido e o plano em aberto são guardados em painel/dados/ (fora do Git): sobrevivem a desligar o painel,
sem retomar nada sozinho; descartar apaga. Só obra.py aciona quem altera o projeto."""
import json, os, secrets, signal, subprocess, threading
from pathlib import Path

import anexos, conversa, estado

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
# liberado: a pessoa escolheu Construir mesmo assim. entrega: a próxima entrega de uma lista.
# aviso: o placar ao começar uma entrega. preparando: a ideia está começando a ser guardada.
# item: o item do Backlog de onde o pedido veio.
# imagens: nomes das imagens anexadas (anexos.py); a lista nunca é alterada no lugar.
EXTRAS = {"liberado": False, "entrega": None, "aviso": "", "preparando": False, "imagens": [],
          "item": ""}
CAMPOS = ("id", "situacao", "pedido", "texto", "motivo", *EXTRAS)
ao_sair_do_marco = None  # obra.py liga aqui o começo automático do "Depois"
# Marcas que o planejador põe no começo de uma linha.
CORRECAO = "Correção de algo já entregue"
FORA = "Fora do marco atual"
GRANDE = "Ideia grande"
BLOQUEIOS = {"fora": "Ideia fora do marco: só Construir mesmo assim libera a decisão.",
             "lista": "Ideia grande: use Aprovar lista, que só guarda a lista."}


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


def tipo_de(texto, liberado=False):
    """O que a pessoa decide: fora (do marco, ainda não liberado), lista ou plano."""
    if not liberado and traz(texto, FORA):
        return "fora"
    return "lista" if traz(texto, GRANDE) else "plano"


def bloqueio(texto, liberado=False):
    """Por que o ok de um plano não vale para este texto; vazio se vale."""
    return BLOQUEIOS.get(tipo_de(texto, liberado), "")


def motivo_fora(texto):
    for linha in texto.splitlines():
        linha = linha.lstrip(" #>*-_")
        if linha.startswith(FORA):
            return linha[len(FORA):].strip(" :*_")
    return ""


def arquivo_aprovado():
    return estado.DADOS / "aprovado.json"


def arquivo_obra():
    """Existe enquanto há uma construção no painel."""
    return estado.DADOS / "obra.json"


def aprovado():
    """O plano aprovado guardado neste computador; None se não houver."""
    try:
        d = json.loads(arquivo_aprovado().read_text())
        return {**EXTRAS, "id": str(d["id"]), "situacao": "aprovado", "pedido": str(d["pedido"]),
                "texto": str(d["texto"]), "motivo": "", "liberado": d.get("liberado") is True,
                "entrega": d.get("entrega"), "imagens": list(d.get("imagens", [])),
                "item": str(d.get("item", ""))}
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError):
        # Ilegível não é livre: só some se a pessoa descartar.
        return {**EXTRAS, "id": "ilegivel", "situacao": "falhou", "pedido": "", "texto": "",
                "motivo": "Não consegui ler o plano aprovado guardado."}


def arquivo_aberto():
    """O pedido ainda não aprovado, para sobreviver a desligar o painel."""
    return estado.DADOS / "aberto.json"


def guardar_aberto():
    """Espelha o pedido em memória; chamado com a trava a cada mudança."""
    arquivo = arquivo_aberto()
    try:
        if not atual:
            arquivo.unlink(missing_ok=True)
            return
        arquivo.parent.mkdir(exist_ok=True)
        tmp = arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps({k: atual[k] for k in (*CAMPOS, "contexto", "novas")}, ensure_ascii=False))
        os.replace(tmp, arquivo)
    except OSError:
        pass


def restaurar():
    """Ao ligar o painel: o pedido em aberto volta parado. Nada é retomado nem começa sozinho."""
    global atual
    with trava:
        if atual or arquivo_obra().exists() or aprovado():
            return
        try:
            d = json.loads(arquivo_aberto().read_text())
            item = novo_item(str(d["pedido"]), imagens=list(d.get("imagens", [])), novas=list(d.get("novas", [])),
                             **{k: d[k] for k in (*CAMPOS, "contexto") if k not in ("pedido", "imagens", "item")},
                             item=str(d.get("item", "")))
        except FileNotFoundError:
            return
        except (OSError, ValueError, KeyError, TypeError):
            item = novo_item("", situacao="falhou", motivo="Não consegui ler o plano em aberto guardado.")
        aviso = ""
        if item["situacao"] == "planejando":
            if item["texto"]:
                aviso = ("Ajuste não aplicado, o plano anterior continua. O painel foi desligado durante o ajuste."
                         + descartar_novas(item))
                item.update(situacao="pronto", motivo=aviso)
            else:
                aviso = "Sem plano: o painel foi desligado durante o planejamento."
                item.update(situacao="falhou", motivo=aviso)
        elif item["preparando"]:
            aviso = 'Ainda não guardei em "Depois". O painel foi desligado.'
            item["motivo"] = aviso
        item["preparando"] = False
        atual = item
        guardar_aberto()
    if aviso:
        conversa.dizer("pandorinha", aviso)


def situacao():
    with trava:
        s = {k: atual[k] for k in CAMPOS} if atual else aprovado()
    if not s:
        terminal = do_terminal()
        if terminal:
            s = {"id": "terminal", "situacao": "terminal", "texto": "", **terminal}
        else:
            s = {"id": "", "situacao": "livre", "pedido": "", "texto": "", "motivo": ""}
    s = {**EXTRAS, **s}
    return {**s, "correcao": traz(s["texto"], CORRECAO), "bloqueio": bloqueio(s["texto"], s["liberado"]),
            "tipo": tipo_de(s["texto"], s["liberado"]), "fora": motivo_fora(s["texto"])}


def conferir_texto(texto, vazio):
    texto = texto.strip() if isinstance(texto, str) else ""
    if not texto:
        raise Recusado(vazio)
    if len(texto) > MAXIMO:
        raise Recusado(f"Texto grande demais: use até {MAXIMO} caracteres.")
    return texto


def conferir_imagens(imagens, com_senha, ja=0):
    if imagens and not com_senha:
        raise Recusado("Para enviar imagem, abra o painel pelo endereço com senha mostrado no terminal.")
    try:
        return anexos.conferir(imagens, ja)
    except anexos.Recusada as motivo:
        raise Recusado(str(motivo))


def guardar_imagens(conferidas):
    try:
        return anexos.guardar(conferidas)
    except anexos.Recusada as motivo:
        raise Recusado(str(motivo))


def descartar_novas(item):
    """Ajuste que não valeu: as imagens dele não seguem com o plano anterior. Devolve o aviso."""
    novas = item["novas"]
    if not novas:
        return ""
    anexos.apagar(novas)
    item.update(imagens=[x for x in item["imagens"] if x not in novas], novas=[])
    return " As imagens deste ajuste foram descartadas: anexe de novo."


def pedir(texto, com_senha=False, imagens=None, item=""):
    texto = conferir_texto(texto, "Escreva o que você quer antes de pedir.")
    criar(texto, "Pedido da pessoa:\n" + texto, com_senha, conferidas=conferir_imagens(imagens, com_senha),
          item=item)


def conferir_livre():
    """Um pedido por vez; chamado com a trava."""
    if atual:
        raise Recusado("Já há um pedido no painel. Descarte-o antes de pedir outro.")
    if arquivo_obra().exists():
        raise Recusado("Há uma construção no painel. Encerre antes de pedir outro.")
    if aprovado():
        raise Recusado("Há um plano aprovado guardado. Descarte a aprovação antes de pedir outro.")
    terminal = do_terminal()
    if terminal:
        raise Recusado(terminal["motivo"])


def novo_item(pedido_da_pessoa, **extras):
    return {**EXTRAS, "id": secrets.token_hex(8), "situacao": "planejando", "pedido": pedido_da_pessoa,
            "texto": "", "motivo": "", "processo": None, "senha": False, "contexto": "", "novas": [], **extras}


def criar(texto, entrada, com_senha, conferidas=(), **extras):
    global atual
    with trava:
        conferir_livre()
        anexos.apagar()  # o que sobrou de um pedido anterior
        imagens = guardar_imagens(conferidas)
        atual = item = novo_item(texto, senha=com_senha, imagens=imagens, **extras)
        conversa.nova(texto, **({"imagens": imagens} if imagens else {}))
        guardar_aberto()
    iniciar(item, entrada)


def iniciar(item, entrada):
    threading.Thread(target=planejar, args=(item, entrada), daemon=True).start()


def na_tela(ident):
    """O plano que a pessoa está vendo; chamado com a trava. Tela antiga é recusada."""
    if not atual or atual["id"] != ident or atual["situacao"] != "pronto":
        raise Recusado("Esse plano já não é o que está no painel.")
    return atual


def ajustar(ident, texto, com_senha=False, imagens=None):
    texto = conferir_texto(texto, "Escreva o que mudar antes de ajustar.")
    with trava:
        item = na_tela(ident)
        novas = guardar_imagens(conferir_imagens(imagens, com_senha, len(item["imagens"])))
        item.update(situacao="planejando", motivo="", processo=None, senha=com_senha, preparando=False,
                    imagens=[*item["imagens"], *novas], novas=novas)
        conversa.dizer("eu", texto, **({"imagens": novas} if novas else {}))
        guardar_aberto()
        entrada = (f"Pedido da pessoa:\n{item['contexto'] or item['pedido']}\n\nPlano atual:\n{item['texto']}\n\n"
                   f"Ajuste pedido:\n{texto}\n\nResponda com o plano (ou a lista) inteiro, já ajustado.")
    iniciar(item, entrada)


def aprovar(ident):
    """Só registra o ok do plano exibido: não inicia nada nem mexe no placar."""
    global atual
    with trava:
        item = na_tela(ident)
        aviso = bloqueio(item["texto"], item["liberado"])
        if aviso:
            raise Recusado(aviso)
        arquivo = arquivo_aprovado()
        arquivo.parent.mkdir(exist_ok=True)
        tmp = arquivo.with_suffix(".tmp")
        tmp.write_text(json.dumps({k: item[k] for k in ("id", "pedido", "texto", "liberado", "entrega", "imagens", "item")},
                                  ensure_ascii=False))
        os.replace(tmp, arquivo)
        atual = None
        guardar_aberto()
        conversa.dizer("eu", "Aprovo o plano.")


def descartar(ident):
    """Encerra o que a pessoa está vendo; um botão de uma tela antiga não atinge um pedido novo."""
    global atual
    with trava:
        if atual and atual["id"] == ident:
            matar(atual["processo"])
            atual = None
            guardar_aberto()
            anexos.apagar()
            conversa.limpar()
            return
        guardado = None if atual else aprovado()
        if guardado and guardado["id"] == ident:
            arquivo_aprovado().unlink()
            anexos.apagar()
            conversa.limpar()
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


def comando(com_imagens=False):
    modelo, sistema = instrucoes()
    # Imagem só entra como mensagem estruturada, que exige a saída no mesmo formato.
    formato = (["--input-format=stream-json", "--output-format=stream-json", "--verbose"] if com_imagens
               else ["--output-format=json"])
    # Só ferramentas de leitura, sem conectores, e o que pediria permissão é negado.
    return [CLAUDE, "--print", *formato, f"--model={modelo}", "--tools=Read,Glob,Grep",
            "--strict-mcp-config", "--permission-mode=dontAsk", "--disable-slash-commands",
            "--no-session-persistence", f"--append-system-prompt={sistema}"]


def so_o_resultado(saida):
    """Da saída em várias linhas, a do resultado final."""
    for linha in reversed(saida.splitlines()):
        try:
            if json.loads(linha).get("type") == "result":
                return linha
        except (ValueError, AttributeError):
            continue
    return ""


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


def contar_o_plano(item):
    """O que chegou do planejamento: o erro, o motivo de ficar fora do marco, o plano ou a lista."""
    if item["motivo"]:
        conversa.dizer("pandorinha", item["motivo"])
        return
    tipo = tipo_de(item["texto"], item["liberado"])
    if tipo == "fora":
        conversa.dizer("pandorinha", "FORA DO MARCO: " + motivo_fora(item["texto"]))
    else:
        conversa.dizer("pandorinha", item["texto"], titulo="LISTA (ideia grande)" if tipo == "lista" else "PLANO")


def planejar(item, entrada):
    try:
        conferir_assinatura()
        imagens = item["imagens"]
        if imagens:
            try:
                blocos = anexos.conteudo(entrada + "\n\nEscreva no plano, em palavras, o que importa das imagens.",
                                         imagens)
            except anexos.Recusada as motivo:
                raise Recusado(str(motivo).rstrip("."))
            entrada = json.dumps({"type": "user", "message": {"role": "user", "content": blocos},
                                  "parent_tool_use_id": None, "session_id": ""}, ensure_ascii=False) + "\n"
        with trava:
            if atual is not item:  # descartado antes de começar
                return
            item["processo"] = processo = subprocess.Popen(
                comando(bool(imagens)), cwd=estado.RAIZ, env=ambiente(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            saida, erros = processo.communicate(entrada, timeout=LIMITE)
        except subprocess.TimeoutExpired:
            matar(processo)
            processo.communicate()
            raise Recusado(f"o planejamento passou de {LIMITE // 60} minutos e foi encerrado")
        if imagens:
            saida = so_o_resultado(saida)
        fim = {"situacao": "pronto", "texto": plano_da_resposta(saida, erros, processo.returncode)}
    except Recusado as motivo:
        fim = {"situacao": "falhou", "motivo": f"Sem plano: {motivo}."}
    except Exception as erro:  # nenhuma falha pode deixar o painel "planejando" para sempre
        matar(item["processo"])
        fim = {"situacao": "falhou", "motivo": f"Sem plano: {erro}."}
    with trava:
        if item["texto"]:  # era um ajuste
            if fim["situacao"] == "pronto":
                fim.update(id=secrets.token_hex(8), motivo="", novas=[])  # plano novo: tela antiga não o aprova
            else:
                aviso = descartar_novas(item) if atual is item else ""  # desligado: restaurar() resolve
                fim = {"situacao": "pronto",
                       "motivo": f"Ajuste não aplicado, o plano anterior continua. {fim['motivo']}{aviso}"}
        item.update(fim)
        na_conversa = atual is item  # desligado ou descartado: nada mais é registrado
        # Como no terminal, guardar em "Depois" começa sozinho; só para quem pediu com a senha.
        sozinho = bool(ao_sair_do_marco and atual is item and item["senha"] and fim["situacao"] == "pronto"
                       and not fim.get("motivo") and tipo_de(item["texto"], item["liberado"]) == "fora")
        item["preparando"] = sozinho
        if na_conversa:
            guardar_aberto()
            contar_o_plano(item)
    if sozinho:
        ao_sair_do_marco(item)

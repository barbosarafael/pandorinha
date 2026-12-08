#!/usr/bin/env python3
"""Registra o andamento da fábrica em painel/dados/estado.json."""
import fcntl, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

import conferencia, ideias

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "painel" / "dados"
ARQUIVO = DADOS / "estado.json"
AGENTES = ("planejador", "construtor", "revisor", "seguranca")
PR = r"https://github\.com/barbosarafael/pandorinha/pull/[1-9][0-9]*"
FABRICA = (".claude/", "painel/", "CLAUDE.md")
META = 5  # pedidos seguidos sem retrabalho que o M1 pede


def placar_vazio():
    """pendentes: PRs entregues esperando o merge. contadas: PRs que já entraram no placar."""
    return {"seguidos": 0, "pendentes": [], "contadas": []}


def vazio(pedido=""):
    return {"pedido": pedido, "aguardando": "", "placar": placar_vazio(),
            "agentes": {a: {"tarefas": [], "resultado": "", "tempo": 0, "desde": None} for a in AGENTES}}


def aberta(t):
    """Tarefa que está contando: iniciada, não concluída e não parada."""
    return t["inicio"] and not t["fim"] and not t.get("parada")


def ate_onde_conta(ag, t):
    """Tarefa só conta com o agente trabalhando: sem o relógio dele, não cresce."""
    return t.get("parada") or (time.time() if ag.get("desde") else t["inicio"])


def interromper(ag):
    """Congela o agente no último sinal de atividade dele: a espera depois disso não conta."""
    desde = ag.get("desde")
    ate = max(ag.get("sinal") or 0, desde) if desde else 0
    if desde:
        ag["tempo"] = ag.get("tempo", 0) + ate - desde
        ag["desde"] = None
    paradas = []
    for n, t in enumerate(ag["tarefas"]):
        if aberta(t):
            t["parada"] = max(ate, t["inicio"])
            paradas.append(n)
    ag["interrompido"] = True
    # Guardado para desfazer se o agente der sinal de que continua rodando.
    ag["congelado"] = {"em": ate, "tarefas": paradas} if desde else None


def interromper_rodando(e, menos=None):
    for ag in e["agentes"].values():
        if ag is not menos and ag.get("desde"):
            interromper(ag)


def retomar(ag):
    ag.pop("interrompido", None)
    ag.pop("congelado", None)


def relogio(e, entrada):
    """Chamado pelos hooks: soma só o tempo em que o agente roda.
    SubagentStart e SubagentStop abrem e fecham; PreToolUse e PostToolUse são sinais de atividade;
    Interrupt é o Esc, que não diz qual agente parou."""
    evento = entrada.get("hook_event_name")
    if evento == "Interrupt":
        interromper_rodando(e)
        e.pop("planejando", None)
        return e
    ag = e["agentes"].get(entrada.get("agent_type"))
    if ag is None:
        return e
    # "planejando" cobre os intervalos em que o planejador não roda mas o plano ainda não chegou à pessoa.
    if evento == "SubagentStart":
        e.pop("planejando", None)
        # A fábrica aciona um de cada vez: quem ainda parecia rodar tinha parado.
        interromper_rodando(e, menos=ag)
        if ag.get("desde"):
            interromper(ag)
        retomar(ag)
        ag["id"] = entrada.get("agent_id")
        ag["desde"] = ag["sinal"] = time.time()
        # Tarefa aberta antes de o agente começar (a da Segurança) conta só daqui em diante.
        for t in ag["tarefas"]:
            if aberta(t):
                t["inicio"] = ag["desde"]
    elif evento == "SubagentStop" and ag.get("desde"):
        ag["tempo"] = ag.get("tempo", 0) + time.time() - ag["desde"]
        ag["desde"] = None
        # Tarefa deixada aberta para aqui: o intervalo até a próxima rodada não é dela.
        for t in ag["tarefas"]:
            if aberta(t):
                t["parada"] = time.time()
        if entrada.get("agent_type") == "planejador":
            e["planejando"] = True
    elif evento in ("PreToolUse", "PostToolUse") and entrada.get("agent_id"):
        congelado = ag.get("congelado")
        # Só um novo uso de ferramenta pelo mesmo agente prova que ele não parou.
        if evento == "PreToolUse" and congelado and entrada["agent_id"] == ag.get("id"):
            ag["desde"] = congelado["em"]
            for n in congelado["tarefas"]:
                ag["tarefas"][n].pop("parada", None)
            retomar(ag)
        if ag.get("desde"):
            ag["sinal"] = time.time()
    return e


def arquivos_da_fabrica(commit):
    """Arquivos da fábrica alterados até o commit revisado; None se não der para conferir."""
    r = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", f"main...{commit}", "--"],
                       cwd=RAIZ, capture_output=True, text=True)
    if r.returncode:
        return None
    return [a for a in r.stdout.split("\0") if a.startswith(FABRICA)]


def limpar_fotos():
    """Apaga as imagens antes/depois, para nada sobrar de uma rodada ou pedido anterior."""
    shutil.rmtree(DADOS / "fotos", ignore_errors=True)


def commit_atual():
    r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=RAIZ, capture_output=True, text=True)
    return None if r.returncode else r.stdout.strip()


def merge_da_pr(pr):
    """(situação, data do merge) segundo o GitHub; None se não der para confirmar. Só consulta."""
    try:
        r = subprocess.run(["gh", "pr", "view", pr, "--json", "state,mergedAt"],
                           cwd=RAIZ, capture_output=True, text=True, timeout=20)
        if r.returncode:
            return None
        d = json.loads(r.stdout)
        return d["state"], d.get("mergedAt") or ""
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def conferir_placar(placar):
    """Aplica ao placar as PRs com merge, na ordem dos merges: pedido soma 1, correção zera.
    Se alguma não puder ser confirmada, nada muda e tudo fica para a próxima vez."""
    situacoes = [(p, merge_da_pr(p["pr"])) for p in placar["pendentes"]]
    if any(s is None for _, s in situacoes):
        print("Placar: não consegui confirmar o merge agora; nada se perde, conta depois.")
        return placar
    for p, _ in sorted((x for x in situacoes if x[1][0] == "MERGED"), key=lambda x: x[1][1]):
        placar["seguidos"] = 0 if p["correcao"] else min(META, placar["seguidos"] + 1)
        placar["contadas"].append(p["pr"])
    # Sem merge continua esperando; fechada sem merge sai sem somar nem zerar.
    placar["pendentes"] = [p for p, s in situacoes if s[0] == "OPEN"]
    return placar


def semear(e):
    """Uma única vez, quando ainda não há avanço registrado: o que veio antes da marcação."""
    if "agentes" in e:  # andamento guardado antes de existir algum agente
        for nome, ag in vazio()["agentes"].items():
            e["agentes"].setdefault(nome, ag)
    if "avanco" in e:
        return e
    lista = e.setdefault("avanco", {}).setdefault("acompanhar-ideias", {})
    lista["1"] = {"situacao": "feita", "pr": "https://github.com/barbosarafael/pandorinha/pull/20"}
    # O pedido que criou a marcação começou antes dela existir.
    if "entrega 2 de entregas/acompanhar-ideias.md" in e.get("pedido", ""):
        lista["2"] = {"situacao": "andamento", "pr": ""}
        e["alvo"] = {"lista": "acompanhar-ideias", "numero": 2}
    return e


def em_andamento(avanco):
    return [(lista, n, r) for lista, entregas in avanco.items()
            for n, r in entregas.items() if r["situacao"] == "andamento"]


def conferir_avanco(avanco):
    """Merge confirmado vira feita; PR fechada sem merge desfaz; o resto fica como está."""
    for lista, n, r in em_andamento(avanco):
        if not r["pr"]:
            continue
        s = merge_da_pr(r["pr"])
        if s is None:
            print("Entregas: não consegui confirmar o merge agora; nada muda, confiro depois.")
        elif s[0] == "MERGED":
            r["situacao"] = "feita"
            guardar_data(r, s[1])
        elif s[0] == "CLOSED":
            del avanco[lista][n]
    return sem_desfeitas(avanco)


def sem_desfeitas(avanco):
    """Entrega desfeita (com merge) sai do avanço: volta a ser a próxima da lista."""
    if not any(r["situacao"] == "feita" for entregas in avanco.values() for r in entregas.values()):
        return avanco
    try:
        numeros = ideias.desfeitas()
    except (OSError, subprocess.SubprocessError):
        return avanco  # sem conseguir ler, nada muda
    for entregas in avanco.values():
        for n in [n for n, r in entregas.items()
                  if r["situacao"] == "feita" and r["pr"].rsplit("/", 1)[-1] in numeros]:
            del entregas[n]
    return avanco


def guardar_data(registro, merge):
    """Só uma data legível é guardada; sem ela, a busca se repete no pedido seguinte."""
    if ideias.data_do_merge(merge):
        registro["merge"] = merge


def buscar_datas(avanco):
    """Entregas feitas ainda sem data do merge. Nunca muda a situação nem uma data já guardada."""
    falhou = False
    for entregas in avanco.values():
        for r in entregas.values():
            if r["situacao"] != "feita" or not r["pr"] or r.get("merge"):
                continue
            s = merge_da_pr(r["pr"])
            if s and s[0] == "MERGED":
                guardar_data(r, s[1])
            falhou = falhou or not r.get("merge")
    if falhou:
        print("Entregas: não consegui a data de algum merge; busco de novo no próximo pedido.")
    return avanco


def proxima(e, args):
    """proxima [lista]: escolhe a entrega deste pedido. Não marca nada: isso só com o ok."""
    e.pop("alvo", None)
    # Quando não começa, também não há planejamento; "Qual lista?" ainda está em curso.
    planejando = e.pop("planejando", None)
    try:
        listas = ideias.marcar(ideias.listas(), e.get("avanco", {}))
    except (OSError, subprocess.SubprocessError):
        print("Não comecei: não consegui ler as listas de entregas.")
        return e
    for lista, n, r in em_andamento(e.get("avanco", {})):
        espera = f"aguarda o merge de {r['pr']}" if r["pr"] else \
            "está em andamento sem PR; se foi abandonada, rode estado.py cancelar-entrega"
        print(f"Não comecei: uma entrega por vez. A entrega {n} da lista {lista} {espera}.")
        return e
    nome = " ".join(args).strip().lower()
    abertas = [x for x in listas if x["entregas"] and not x["concluida"]]
    if nome:
        abertas = [x for x in abertas if nome in (x["id"], x["nome"].lower())]
    if not abertas:
        print("Não comecei: não há entrega pendente" + (" nessa lista." if nome else "."))
    elif len(abertas) > 1:
        e["planejando"] = planejando
        print("Qual lista? " + ", ".join(x["id"] for x in abertas))
    else:
        lista = abertas[0]
        item = next(x for x in lista["entregas"] if x["situacao"] == "proxima")
        e["planejando"] = planejando
        e["alvo"] = {"lista": lista["id"], "numero": item["numero"]}
        e["pedido"] = f"{lista['nome']}, entrega {item['numero']}: {item['nome']}"
        print(f"{e['pedido']}\nVocê ganha: {item['ganha']}\nPronta quando: {item['pronta']}")
    return e


def comecar_entrega(e, args=()):
    """Com o ok do plano, a entrega escolhida fica em andamento.
    O painel passa um sinal, para depois desfazer só a marca que ele mesmo fez."""
    alvo = e.get("alvo")
    if not alvo or em_andamento(e.get("avanco", {})):
        print("Nada marcado: escolha antes com estado.py proxima, uma entrega por vez.")
        return e
    lista = e.setdefault("avanco", {}).setdefault(alvo["lista"], {})
    if str(alvo["numero"]) not in lista:
        lista[str(alvo["numero"])] = {"situacao": "andamento", "pr": ""}
        e.pop("marca", None)
        if args:
            e["marca"] = args[0]
    return e


def cancelar_entrega(e):
    """Desfaz o andamento deste pedido, ou o de um pedido abandonado antes da PR."""
    e.pop("marca", None)
    alvo = e.pop("alvo", None) or {}
    for lista, n, r in em_andamento(e.get("avanco", {})):
        if not r["pr"] or (lista, n) == (alvo.get("lista"), str(alvo.get("numero"))):
            del e["avanco"][lista][n]
    return e


def soltar_entrega(e, args):
    """Cancela a entrega só se a marca em andamento ainda for a deste sinal."""
    if args and e.get("marca") == args[0]:
        return cancelar_entrega(e)
    return e


def anotar_pr_da_entrega(e, pr):
    alvo = e.get("alvo")
    if not alvo:
        return
    r = e.get("avanco", {}).get(alvo["lista"], {}).get(str(alvo["numero"]))
    if r and r["situacao"] == "andamento":
        r["pr"] = pr


def novo(e, args):
    placar = conferir_placar(e.get("placar") or placar_vazio())
    avanco = {"avanco": buscar_datas(conferir_avanco(e["avanco"]))} if "avanco" in e else {}
    print(f"Placar M1: {placar['seguidos']} de {META} pedidos seguidos sem retrabalho")
    limpar_fotos()
    marca = {"marca": e["marca"]} if "marca" in e else {}  # acompanha o avanço, que continua
    # "conta" marca o pedido que começou já com o placar.
    return {**vazio(" ".join(args)), **avanco, **marca, "placar": placar, "conta": True,
            "planejando": True}


def conferir_merges(e):
    """O painel percebeu um merge ou fechamento: atualiza placar e avanço sem esperar o pedido seguinte."""
    e["placar"] = conferir_placar(e.get("placar") or placar_vazio())
    if "avanco" in e:
        e["avanco"] = buscar_datas(conferir_avanco(e["avanco"]))
    return e


def correcao(e, args):
    """Registra o que a pessoa confirmou ao aprovar o plano. Vale quando a PR tiver merge."""
    if args not in (["sim"], ["nao"]):
        sys.exit("uso: estado.py correcao sim|nao")
    e["correcao"] = args == ["sim"]
    e.pop("planejando", None)
    return e


def anotar_entrega(e, pr):
    """Deixa a PR entregue esperando o merge; cada PR entra no placar só uma vez."""
    placar = e.setdefault("placar", placar_vazio())
    if not e.get("conta") or pr in placar["contadas"]:
        return
    placar["pendentes"] = [p for p in placar["pendentes"] if p["pr"] != pr]
    placar["pendentes"].append({"pr": pr, "correcao": bool(e.get("correcao"))})


def visual(e, args):
    """Situação das imagens do commit informado. Começa uma nova revisão: o parecer anterior deixa de valer."""
    if len(args) < 2 or args[0] not in ("ok", "nada", "falhou"):
        sys.exit("uso: estado.py visual ok|nada|falhou <commit> [motivo]")
    e.pop("parecer", None)
    e.pop("entrega", None)
    esquecer_seguranca(e)
    e["visual"] = {"situacao": args[0], "motivo": " ".join(args[2:]).strip(), "commit": args[1]}
    return e


def parecer(e, args):
    """parecer pode | parecer nao <motivo>; o que mudou vem pela entrada."""
    e.pop("parecer", None)
    e.pop("entrega", None)
    esquecer_seguranca(e)
    pode, motivo = args[:1] == ["pode"], " ".join(args[1:]).strip()
    if not (pode and not motivo) and not (args[:1] == ["nao"] and motivo):
        sys.exit("uso: estado.py parecer pode | parecer nao <motivo>")
    mudou = sys.stdin.read().strip()
    if not mudou:
        sys.exit("informe o que mudou pela entrada")
    commit = commit_atual()
    if not commit or (e.get("visual") or {}).get("commit") != commit:
        # Sem sys.exit: o parecer anterior precisa sair do arquivo.
        print("parecer recusado: o visual não é do último commit; rode python3 painel/foto.py")
        return e
    e["parecer"] = {"pode": pode, "motivo": motivo, "mudou": mudou, "commit": commit}
    print("PODE APROVAR" if pode else f"NÃO APROVE, porque {motivo}")
    return e


def arquivo_conferido():
    return DADOS / "seguranca.diff"


def esquecer_seguranca(e):
    """Nova rodada: a conferência anterior deixa de valer e sai da tela."""
    if e.pop("seguranca", None) or e["agentes"].get("seguranca", {}).get("resultado"):
        e["agentes"]["seguranca"] = vazio()["agentes"]["seguranca"]


def seguranca(e, args):
    """seguranca preparar | registrar (resposta do agente pela entrada) | conferir | refazer"""
    acao = args[0] if args else ""
    ag = e["agentes"]["seguranca"]
    if acao == "preparar":
        e.pop("entrega", None)
        e["seguranca"] = r = conferencia.preparar(RAIZ, arquivo_conferido())
        ag["resultado"] = ""
        ag["tarefas"] = [{"nome": "Conferir o que mudou", "inicio": time.time(), "fim": None}]
        if r["situacao"] == "pendente":
            print(f"Conferência preparada. Passe ao agente seguranca o arquivo:\n{arquivo_conferido()}")
            return e
    elif acao == "registrar":
        texto = " ".join(args[1:]) or sys.stdin.read()
        e["seguranca"] = r = conferencia.registrar(RAIZ, e.get("seguranca"), texto)
        arquivo_conferido().unlink(missing_ok=True)
    elif acao == "conferir":
        e["seguranca"] = r = conferencia.revalidar(RAIZ, e.get("seguranca"))
    elif acao == "refazer":
        r = e.get("seguranca") or {}
        if r.get("situacao") != "bloqueado":
            print("Nada a refazer: não há bloqueio de segurança.")
        elif r.get("refeito"):
            print("Nada a refazer: os commits deste bloqueio já foram desfeitos.")
        elif conferencia.refazer(RAIZ):
            r["refeito"] = True
            print("Commits desfeitos, arquivos mantidos: corrija e salve de novo.")
        else:
            print("Não refiz: a branch já foi enviada ou não é da fábrica.")
        return e
    else:
        sys.exit("uso: estado.py seguranca preparar|registrar|conferir|refazer")
    for t in ag["tarefas"]:
        t["fim"] = t["fim"] or ate_onde_conta(ag, t)
    ag["resultado"] = conferencia.resumo(r)
    print(ag["resultado"])
    return e


def entrega(e, args):
    """Guarda a PR e o commit revisado para o botão do painel."""
    e.pop("entrega", None)
    if len(args) != 2 or not re.fullmatch(PR, args[0]) or not re.fullmatch("[0-9a-f]{40}", args[1]):
        print("entrega recusada: informe o link de uma PR deste repositório e o commit completo")
        return e
    p = e.get("parecer") or {}
    if not p.get("pode") or p.get("commit") != args[1] or (e.get("visual") or {}).get("commit") != args[1]:
        print("entrega recusada: falta o parecer pode aprovar para este commit")
        return e
    s = e.get("seguranca") or {}
    if s.get("situacao") not in conferencia.LIBERAM or s.get("commit") != args[1]:
        print("entrega recusada: falta a conferência de segurança deste commit")
        return e
    e["entrega"] = {"pr": args[0], "commit": args[1], "fabrica": arquivos_da_fabrica(args[1])}
    anotar_entrega(e, args[0])
    anotar_pr_da_entrega(e, args[0])
    return e


def descartar_plano(e):
    """O Descartar do painel para um pedido do terminal: libera o painel, sem mexer no projeto."""
    e.pop("planejando", None)
    e["aguardando"] = ""
    if e["agentes"]["planejador"].get("desde"):
        interromper(e["agentes"]["planejador"])
    return e


def aplicar(e, cmd, args):
    if cmd == "novo":
        return novo(e, args)
    if cmd == "conferir-merges":
        return conferir_merges(e)
    if cmd == "correcao":
        return correcao(e, args)
    if cmd == "entrega":
        return entrega(e, args)
    if cmd == "seguranca":
        return seguranca(e, args)
    if cmd == "proxima":
        return proxima(e, args)
    if cmd == "comecar-entrega":
        return comecar_entrega(e, args)
    if cmd == "cancelar-entrega":
        return cancelar_entrega(e)
    if cmd == "soltar-entrega":
        return soltar_entrega(e, args)
    if cmd == "visual":
        return visual(e, args)
    if cmd == "parecer":
        return parecer(e, args)
    if cmd == "relogio":
        return relogio(e, json.load(sys.stdin))
    if cmd == "agente":
        # A construção pelo painel não passa pelos avisos de início e fim dos agentes.
        return relogio(e, {"hook_event_name": args[0], "agent_type": args[1]})
    if cmd == "limpar-parecer":
        e["agentes"]["revisor"]["resultado"] = ""  # nova revisão: o resultado anterior não vale
        esquecer_seguranca(e)
        e.pop("parecer", None)
        e.pop("entrega", None)
        return e
    if cmd == "descartar-plano":
        return descartar_plano(e)
    if cmd in ("aguardar", "liberar"):
        e.pop("planejando", None)
    if cmd == "aguardar":
        e["aguardando"] = " ".join(args)
        # Na vez da pessoa nenhum agente roda: relógio aberto é de chamada interrompida.
        interromper_rodando(e)
        return e
    if cmd == "liberar":
        e["aguardando"] = ""
        return e
    if cmd not in ("tarefas", "iniciar", "concluir", "resultado", "interrompido") or not args or args[0] not in AGENTES:
        sys.exit("uso: estado.py novo|correcao|aguardar|liberar|visual|parecer|seguranca|entrega|proxima|comecar-entrega|cancelar-entrega|tarefas|iniciar|concluir|resultado|interrompido ...")
    ag = e["agentes"][args[0]]
    if cmd == "tarefas":
        for nome in args[1:]:
            ag["tarefas"].append({"nome": nome, "inicio": None, "fim": None})
            print(f"{len(ag['tarefas'])}: {nome}")
    elif cmd == "interrompido":
        # O coordenador soube da parada; repetir não muda nada.
        if not ag.get("interrompido"):
            interromper(ag)
        if args[0] == "planejador":
            e.pop("planejando", None)
    elif cmd == "resultado":
        ag["resultado"] = (" ".join(args[1:]) or sys.stdin.read()).strip()
    else:
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 0
        if not 1 <= n <= len(ag["tarefas"]):
            sys.exit("tarefa inexistente")
        t = ag["tarefas"][n - 1]
        if ag.get("desde"):
            ag["sinal"] = time.time()  # nenhuma tarefa passa do último sinal do agente
        if cmd == "iniciar":
            # Uma tarefa conta por vez, senão a soma passaria do total.
            for outra in ag["tarefas"]:
                if outra is not t and aberta(outra):
                    outra["parada"] = ate_onde_conta(ag, outra)
            # Tarefa não concluída soma por cima do que já tinha.
            feito = ate_onde_conta(ag, t) - t["inicio"] if t["inicio"] and not t["fim"] else 0
            t.pop("parada", None)
            t["inicio"], t["fim"] = time.time() - feito, None
        elif not t["fim"]:
            t["inicio"] = t["inicio"] or time.time()
            t["fim"] = ate_onde_conta(ag, t)
    return e


def gravar(cmd, args):
    DADOS.mkdir(exist_ok=True)
    with open(DADOS / ".trava", "w") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        estado = json.loads(ARQUIVO.read_text()) if ARQUIVO.exists() else vazio()
        estado = aplicar(semear(estado), cmd, args)
        tmp = ARQUIVO.with_suffix(".tmp")
        tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=1))
        os.replace(tmp, ARQUIVO)


def main():
    if len(sys.argv) < 2:
        sys.exit("informe um comando")
    gravar(sys.argv[1], sys.argv[2:])


if __name__ == "__main__":
    main()

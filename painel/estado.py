#!/usr/bin/env python3
"""Registra o andamento da fábrica em painel/dados/estado.json."""
import fcntl, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "painel" / "dados"
ARQUIVO = DADOS / "estado.json"
AGENTES = ("planejador", "construtor", "revisor")
PR = r"https://github\.com/barbosarafael/pandorinha/pull/[1-9][0-9]*"
FABRICA = (".claude/", "painel/", "CLAUDE.md")
META = 5  # pedidos seguidos sem retrabalho que o M1 pede


def placar_vazio():
    """pendentes: PRs entregues esperando o merge. contadas: PRs que já entraram no placar."""
    return {"seguidos": 0, "pendentes": [], "contadas": []}


def vazio(pedido=""):
    return {"pedido": pedido, "aguardando": "", "placar": placar_vazio(),
            "agentes": {a: {"tarefas": [], "resultado": "", "tempo": 0, "desde": None} for a in AGENTES}}


def interromper(ag):
    """Congela o agente no último sinal de atividade dele: a espera depois disso não conta."""
    desde = ag.get("desde")
    ate = max(ag.get("sinal") or 0, desde) if desde else time.time()
    if desde:
        ag["tempo"] = ag.get("tempo", 0) + ate - desde
        ag["desde"] = None
    paradas = []
    for n, t in enumerate(ag["tarefas"]):
        if t["inicio"] and not t["fim"] and not t.get("parada"):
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
        return e
    ag = e["agentes"].get(entrada.get("agent_type"))
    if ag is None:
        return e
    if evento == "SubagentStart":
        # A fábrica aciona um de cada vez: quem ainda parecia rodar tinha parado.
        interromper_rodando(e, menos=ag)
        if ag.get("desde"):
            interromper(ag)
        retomar(ag)
        ag["id"] = entrada.get("agent_id")
        ag["desde"] = ag["sinal"] = time.time()
    elif evento == "SubagentStop" and ag.get("desde"):
        ag["tempo"] = ag.get("tempo", 0) + time.time() - ag["desde"]
        ag["desde"] = None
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


def novo(e, args):
    placar = conferir_placar(e.get("placar") or placar_vazio())
    print(f"Placar M1: {placar['seguidos']} de {META} pedidos seguidos sem retrabalho")
    limpar_fotos()
    # "conta" marca o pedido que começou já com o placar.
    return {**vazio(" ".join(args)), "placar": placar, "conta": True}


def correcao(e, args):
    """Registra o que a pessoa confirmou ao aprovar o plano. Vale quando a PR tiver merge."""
    if args not in (["sim"], ["nao"]):
        sys.exit("uso: estado.py correcao sim|nao")
    e["correcao"] = args == ["sim"]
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
    e["visual"] = {"situacao": args[0], "motivo": " ".join(args[2:]).strip(), "commit": args[1]}
    return e


def parecer(e, args):
    """parecer pode | parecer nao <motivo>; o que mudou vem pela entrada."""
    e.pop("parecer", None)
    e.pop("entrega", None)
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
    e["entrega"] = {"pr": args[0], "commit": args[1], "fabrica": arquivos_da_fabrica(args[1])}
    anotar_entrega(e, args[0])
    return e


def aplicar(e, cmd, args):
    if cmd == "novo":
        return novo(e, args)
    if cmd == "correcao":
        return correcao(e, args)
    if cmd == "entrega":
        return entrega(e, args)
    if cmd == "visual":
        return visual(e, args)
    if cmd == "parecer":
        return parecer(e, args)
    if cmd == "relogio":
        return relogio(e, json.load(sys.stdin))
    if cmd == "aguardar":
        e["aguardando"] = " ".join(args)
        # Na vez da pessoa nenhum agente roda: relógio aberto é de chamada interrompida.
        interromper_rodando(e)
        for ag in e["agentes"].values():
            # Tarefa aberta para de contar e continua parada depois de liberar.
            for t in ag["tarefas"]:
                if t["inicio"] and not t["fim"] and not t.get("parada"):
                    t["parada"] = time.time()
        return e
    if cmd == "liberar":
        e["aguardando"] = ""
        return e
    if cmd not in ("tarefas", "iniciar", "concluir", "resultado", "interrompido") or not args or args[0] not in AGENTES:
        sys.exit("uso: estado.py novo|correcao|aguardar|liberar|visual|parecer|entrega|tarefas|iniciar|concluir|resultado|interrompido ...")
    ag = e["agentes"][args[0]]
    if cmd == "tarefas":
        for nome in args[1:]:
            ag["tarefas"].append({"nome": nome, "inicio": None, "fim": None})
            print(f"{len(ag['tarefas'])}: {nome}")
    elif cmd == "interrompido":
        # O coordenador soube da parada; repetir não muda nada.
        if not ag.get("interrompido"):
            interromper(ag)
    elif cmd == "resultado":
        ag["resultado"] = (" ".join(args[1:]) or sys.stdin.read()).strip()
    else:
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 0
        if not 1 <= n <= len(ag["tarefas"]):
            sys.exit("tarefa inexistente")
        t = ag["tarefas"][n - 1]
        if cmd == "iniciar":
            parada = t.pop("parada", None)
            # Tarefa que estava parada soma por cima do que já tinha.
            feito = parada - t["inicio"] if parada and not t["fim"] else 0
            t["inicio"], t["fim"] = time.time() - feito, None
        else:
            t["inicio"] = t["inicio"] or time.time()
            t["fim"] = t.get("parada") or time.time()
    return e


def gravar(cmd, args):
    DADOS.mkdir(exist_ok=True)
    with open(DADOS / ".trava", "w") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        estado = json.loads(ARQUIVO.read_text()) if ARQUIVO.exists() else vazio()
        estado = aplicar(estado, cmd, args)
        tmp = ARQUIVO.with_suffix(".tmp")
        tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=1))
        os.replace(tmp, ARQUIVO)


def main():
    if len(sys.argv) < 2:
        sys.exit("informe um comando")
    gravar(sys.argv[1], sys.argv[2:])


if __name__ == "__main__":
    main()

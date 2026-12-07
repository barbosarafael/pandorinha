#!/usr/bin/env python3
"""Registra o andamento da fábrica em painel/dados/estado.json."""
import fcntl, json, os, re, subprocess, sys, time
from pathlib import Path

DADOS = Path(__file__).resolve().parent / "dados"
ARQUIVO = DADOS / "estado.json"
AGENTES = ("planejador", "construtor", "revisor")
PR = r"https://github\.com/barbosarafael/pandorinha/pull/[1-9][0-9]*"
FABRICA = (".claude/", "painel/", "CLAUDE.md")


def vazio(pedido=""):
    return {"pedido": pedido, "aguardando": "",
            "agentes": {a: {"tarefas": [], "resultado": "", "tempo": 0, "desde": None} for a in AGENTES}}


def relogio(e, entrada):
    """Chamado pelos hooks SubagentStart e SubagentStop: soma só o tempo em que o agente roda."""
    ag = e["agentes"].get(entrada.get("agent_type"))
    if ag is None:
        return e
    if entrada.get("hook_event_name") == "SubagentStart":
        ag["desde"] = time.time()
    elif entrada.get("hook_event_name") == "SubagentStop" and ag.get("desde"):
        ag["tempo"] = ag.get("tempo", 0) + time.time() - ag["desde"]
        ag["desde"] = None
    return e


def arquivos_da_fabrica(commit):
    """Arquivos da fábrica alterados até o commit revisado; None se não der para conferir."""
    r = subprocess.run(["git", "diff", "--name-only", "--no-renames", "-z", f"main...{commit}", "--"],
                       cwd=DADOS.parent.parent, capture_output=True, text=True)
    if r.returncode:
        return None
    return [a for a in r.stdout.split("\0") if a.startswith(FABRICA)]


def entrega(e, args):
    """Guarda a PR e o commit revisado para o botão do painel."""
    e.pop("entrega", None)
    if len(args) != 2 or not re.fullmatch(PR, args[0]) or not re.fullmatch("[0-9a-f]{40}", args[1]):
        print("entrega recusada: informe o link de uma PR deste repositório e o commit completo")
        return e
    e["entrega"] = {"pr": args[0], "commit": args[1], "fabrica": arquivos_da_fabrica(args[1])}
    return e


def aplicar(e, cmd, args):
    if cmd == "novo":
        return vazio(" ".join(args))
    if cmd == "entrega":
        return entrega(e, args)
    if cmd == "relogio":
        return relogio(e, json.load(sys.stdin))
    if cmd == "aguardar":
        e["aguardando"] = " ".join(args)
        # Na vez da pessoa nenhum agente roda: relógio aberto é de chamada interrompida.
        for ag in e["agentes"].values():
            ag["desde"] = None
            # Tarefa aberta para de contar e continua parada depois de liberar.
            for t in ag["tarefas"]:
                if t["inicio"] and not t["fim"] and not t.get("parada"):
                    t["parada"] = time.time()
        return e
    if cmd == "liberar":
        e["aguardando"] = ""
        return e
    if cmd not in ("tarefas", "iniciar", "concluir", "resultado") or not args or args[0] not in AGENTES:
        sys.exit("uso: estado.py novo|aguardar|liberar|entrega|tarefas|iniciar|concluir|resultado ...")
    ag = e["agentes"][args[0]]
    if cmd == "tarefas":
        for nome in args[1:]:
            ag["tarefas"].append({"nome": nome, "inicio": None, "fim": None})
            print(f"{len(ag['tarefas'])}: {nome}")
    elif cmd == "resultado":
        ag["resultado"] = (" ".join(args[1:]) or sys.stdin.read()).strip()
    else:
        n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 0
        if not 1 <= n <= len(ag["tarefas"]):
            sys.exit("tarefa inexistente")
        t = ag["tarefas"][n - 1]
        if cmd == "iniciar":
            t["inicio"], t["fim"] = time.time(), None
            t.pop("parada", None)
        else:
            t["inicio"] = t["inicio"] or time.time()
            t["fim"] = t.get("parada") or time.time()
    return e


def main():
    if len(sys.argv) < 2:
        sys.exit("informe um comando")
    DADOS.mkdir(exist_ok=True)
    with open(DADOS / ".trava", "w") as trava:
        fcntl.flock(trava, fcntl.LOCK_EX)
        estado = json.loads(ARQUIVO.read_text()) if ARQUIVO.exists() else vazio()
        estado = aplicar(estado, sys.argv[1], sys.argv[2:])
        tmp = ARQUIVO.with_suffix(".tmp")
        tmp.write_text(json.dumps(estado, ensure_ascii=False, indent=1))
        os.replace(tmp, ARQUIVO)


if __name__ == "__main__":
    main()

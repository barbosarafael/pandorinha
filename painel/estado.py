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
    return e


def aplicar(e, cmd, args):
    if cmd == "novo":
        limpar_fotos()
        return vazio(" ".join(args))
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
        sys.exit("uso: estado.py novo|aguardar|liberar|visual|parecer|entrega|tarefas|iniciar|concluir|resultado ...")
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

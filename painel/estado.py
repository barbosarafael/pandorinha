#!/usr/bin/env python3
"""Registra o andamento da fábrica em painel/dados/estado.json."""
import fcntl, json, os, sys, time
from pathlib import Path

DADOS = Path(__file__).resolve().parent / "dados"
ARQUIVO = DADOS / "estado.json"
AGENTES = ("planejador", "construtor", "revisor")


def vazio(pedido=""):
    return {"pedido": pedido, "aguardando": "",
            "agentes": {a: {"tarefas": [], "resultado": ""} for a in AGENTES}}


def aplicar(e, cmd, args):
    if cmd == "novo":
        return vazio(" ".join(args))
    if cmd == "aguardar":
        e["aguardando"] = " ".join(args)
        return e
    if cmd == "liberar":
        e["aguardando"] = ""
        return e
    if cmd not in ("tarefas", "iniciar", "concluir", "resultado") or not args or args[0] not in AGENTES:
        sys.exit("uso: estado.py novo|aguardar|liberar|tarefas|iniciar|concluir|resultado ...")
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
        else:
            t["inicio"] = t["inicio"] or time.time()
            t["fim"] = time.time()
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

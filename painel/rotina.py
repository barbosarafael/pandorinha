#!/usr/bin/env python3
"""As duas ações da rotina que rodam sem pedir permissão, em formato fechado.
A PR só é enviada e aberta com a conferência de segurança deste commit.
Uso: rotina.py salvar <mensagem> <arquivo>...  |  rotina.py pr <título> <texto>"""
import json, subprocess, sys
from pathlib import Path

import conferencia, estado

RAIZ = Path(__file__).resolve().parent.parent
USO = "uso: rotina.py salvar <mensagem> <arquivo>...  |  rotina.py pr <título> <texto>"
# Imagens da tela e dados locais nunca vão para o Git.
LOCAL = "painel/dados/"


def rodar(*comando):
    r = subprocess.run(comando, cwd=RAIZ)
    if r.returncode:
        sys.exit(r.returncode)


def saida(*comando):
    return subprocess.run(comando, cwd=RAIZ, capture_output=True, text=True, check=True).stdout


def salvar(mensagem, arquivos):
    # Nada que pareça opção: sem -f, --amend ou --no-verify.
    if any(a.startswith("-") for a in arquivos):
        sys.exit("recusado: informe só nomes de arquivo, sem opções")
    # Sem -f, o Git recusa arquivos ignorados.
    rodar("git", "add", "--", *arquivos)
    if any(a.startswith(LOCAL) for a in saida("git", "diff", "--cached", "--name-only", "-z").split("\0")):
        sys.exit("recusado: há arquivo de painel/dados/ preparado para o commit")
    rodar("git", "commit", f"--message={mensagem}")


def conferir_seguranca():
    """Sem conferência liberada para exatamente o que está aqui, nada é enviado."""
    try:
        estado.gravar("seguranca", ["conferir"])  # mostra o motivo e leva ao painel
        situacao = json.loads(estado.ARQUIVO.read_text())["seguranca"]["situacao"]
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        sys.exit("recusado: não consegui ler a conferência de segurança")
    if situacao not in conferencia.LIBERAM:
        sys.exit("recusado: a PR não foi aberta")


def main(args):
    cmd, resto = args[:1], args[1:]
    salvando = cmd == ["salvar"] and len(resto) >= 2
    if not salvando and not (cmd == ["pr"] and len(resto) == 2):
        sys.exit(USO)
    if not saida("git", "branch", "--show-current").startswith("pandorinha/"):
        sys.exit("recusado: só em uma branch pandorinha/")
    if salvando:
        salvar(resto[0], resto[1:])
    else:
        conferir_seguranca()
        rodar("git", "push", "-u", "origin", "HEAD")
        # Destino, origem e repositório não são escolhidos por quem chama.
        rodar("gh", "pr", "create", "--base=main", f"--title={resto[0]}", f"--body={resto[1]}")


if __name__ == "__main__":
    main(sys.argv[1:])

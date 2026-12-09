#!/usr/bin/env python3
"""Rodapé do Claude Code neste projeto: mostra o rodapé que a pessoa já tinha e, abaixo, uma linha curta
com o US$ da conversa e a conferência. Roda sozinho (statusLine) e nunca atrapalha a conversa."""
import json, os, subprocess, sys
from pathlib import Path

import consumo


def da_pessoa(entrada):
    """A saída do rodapé configurado na conta da pessoa, que o deste projeto encobriria."""
    pasta = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    comando = json.loads((pasta / "settings.json").read_text())["statusLine"]["command"]
    if "rodape.py" in comando:
        return ""
    r = subprocess.run(comando, shell=True, input=entrada, capture_output=True, text=True, timeout=3)
    return r.stdout.rstrip("\n")


def dolar(valor):
    return "menos de US$ 0,01" if valor < 0.01 else f"US$ {valor:.2f}".replace(".", ",")


def linha(c):
    if not c:
        return "US$: aguardando a primeira resposta"
    if c["estado"] == consumo.NAO_CONFERIDO:
        return f"não conferido: {c['motivo']}"
    marca = "conferido ✓" if c["estado"] == consumo.BATEU else "não bateu"
    return f"nosso {dolar(c['nosso'])} · Claude Code {dolar(c['claude'])} · {marca}"


def main():
    entrada = sys.stdin.read()
    try:
        antes = da_pessoa(entrada)
        if antes:
            print(antes)
    except Exception:
        pass  # sem rodapé da pessoa, ou ele falhou
    try:
        print(linha(consumo.conferir(json.loads(entrada))))
    except Exception:
        print("não conferido: não consegui ler esta conversa")


if __name__ == "__main__":
    main()

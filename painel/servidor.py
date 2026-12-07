#!/usr/bin/env python3
"""Abre o painel em http://localhost:8765 (acessível só nesta máquina)."""
import json, subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import estado, ideias


def listas_com_avanco():
    e = json.loads(estado.ARQUIVO.read_text()) if estado.ARQUIVO.exists() else estado.vazio()
    avanco = estado.semear(e)["avanco"]
    listas = ideias.marcar(ideias.listas(), avanco)
    for lista in listas:
        if lista["concluida"]:
            lista["duracao"] = ideias.duracao(lista, avanco[lista["id"]])
    return listas


class Quieto(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path.split("?")[0] != "/ideias.json":
            return super().do_GET()
        try:
            corpo = json.dumps(listas_com_avanco(), ensure_ascii=False).encode()
        except (OSError, ValueError, subprocess.SubprocessError):
            # Erro não pode parecer "nenhuma lista".
            return self.send_error(500)
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)


def main():
    pasta = str(Path(__file__).resolve().parent)
    print("Painel em http://localhost:8765  (Ctrl+C para parar)")
    ThreadingHTTPServer(("127.0.0.1", 8765), partial(Quieto, directory=pasta)).serve_forever()


if __name__ == "__main__":
    main()

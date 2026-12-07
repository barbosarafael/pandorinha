#!/usr/bin/env python3
"""Abre o painel em http://localhost:8765 (acessível só nesta máquina)."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Quieto(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


pasta = str(Path(__file__).resolve().parent)
print("Painel em http://localhost:8765  (Ctrl+C para parar)")
ThreadingHTTPServer(("127.0.0.1", 8765), partial(Quieto, directory=pasta)).serve_forever()

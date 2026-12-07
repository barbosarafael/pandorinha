#!/usr/bin/env python3
"""Abre o painel em http://localhost:8765 (acessível só nesta máquina)."""
import json, secrets, signal, subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import estado, ideias, pedido

# Só a própria tela conhece a chave; muda a cada vez que o painel é ligado.
CHAVE = secrets.token_hex(16)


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
        # Nenhuma outra página pode embutir o painel e induzir um clique.
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        super().end_headers()

    def endereco_do_painel(self):
        """Outro nome apontando para esta máquina não é o painel."""
        porta = self.server.server_port
        return self.headers.get("Host") in (f"localhost:{porta}", f"127.0.0.1:{porta}")

    def responder(self, dados, codigo=200):
        corpo = json.dumps(dados, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        if not self.endereco_do_painel():
            return self.send_error(403)
        caminho = self.path.split("?")[0]
        if caminho == "/pedido.json":
            return self.responder({**pedido.situacao(), "chave": CHAVE})
        if caminho != "/ideias.json":
            return super().do_GET()
        try:
            listas = listas_com_avanco()
        except (OSError, ValueError, subprocess.SubprocessError):
            # Erro não pode parecer "nenhuma lista".
            return self.send_error(500)
        self.responder(listas)

    def do_POST(self):
        if not (self.endereco_do_painel()
                and self.headers.get("Origin") == f"http://{self.headers.get('Host')}"
                and self.headers.get("Content-Type") == "application/json"
                and secrets.compare_digest(self.headers.get("X-Chave", "").encode(), CHAVE.encode())):
            return self.responder({"motivo": "Pedido recusado: recarregue o painel e tente de novo."}, 403)
        try:
            tamanho = int(self.headers.get("Content-Length", ""))
            if not 0 < tamanho <= 8 * pedido.MAXIMO:
                return self.responder({"motivo": "Pedido grande demais ou vazio."}, 413)
            dados = json.loads(self.rfile.read(tamanho))
            if self.path == "/pedir":
                pedido.pedir(dados.get("texto"))
            elif self.path == "/ajustar":
                pedido.ajustar(dados.get("id"), dados.get("texto"))
            elif self.path == "/aprovar":
                pedido.aprovar(dados.get("id"))
            elif self.path == "/descartar":
                pedido.descartar(dados.get("id"))
            else:
                return self.send_error(404)
        except pedido.Recusado as motivo:
            return self.responder({"motivo": str(motivo)}, 409)
        except (OSError, ValueError, AttributeError):
            return self.responder({"motivo": "Não consegui fazer isso agora."}, 500)
        self.responder({})


def desligar(*_):
    raise KeyboardInterrupt


def main():
    pasta = str(Path(__file__).resolve().parent)
    # Fechar o terminal também encerra o planejamento em andamento.
    signal.signal(signal.SIGTERM, desligar)
    signal.signal(signal.SIGHUP, desligar)
    print("Painel em http://localhost:8765  (Ctrl+C para parar)")
    try:
        ThreadingHTTPServer(("127.0.0.1", 8765), partial(Quieto, directory=pasta)).serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        pedido.encerrar()


if __name__ == "__main__":
    main()

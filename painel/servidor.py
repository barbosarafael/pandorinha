#!/usr/bin/env python3
"""Abre o painel em http://localhost:8765 (acessível só nesta máquina)."""
import json, os, secrets, signal, subprocess, sys, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import anexos, ciclo, consumo, conversa, estado, fila, ideias, obra, orcamento, pedido

# Só a própria tela conhece a chave; muda a cada vez que o painel é ligado.
CHAVE = secrets.token_hex(16)
# Muda a cada vez que o painel liga: a aba aberta percebe e carrega a tela nova.
VERSAO = secrets.token_hex(8)
# Tudo o que aciona quem altera o projeto exige esta senha: ela só aparece no terminal que ligou o painel,
# nunca é entregue por nenhum endereço nem gravada em disco.
SENHA = secrets.token_urlsafe(16)
COM_SENHA = ("/construir", "/tentar", "/guardar-lista", "/guardar-ideia",
             "/comecar", "/comecar-item", "/remover-item", "/atualizar", "/desfazer",
             "/fila", "/fila-continuar", "/fila-pular", "/fila-tirar", "/fila-encerrar", "/orcamento")
# A tela é a de quando o painel foi ligado: a fábrica alterar o projeto não a muda.
TELA = (Path(__file__).resolve().parent / "index.html").read_bytes()
FOTOS = ("/dados/fotos/antes.png", "/dados/fotos/depois.png")
ANEXOS = "/anexos/"
# Só o Pedir e o Ajustar levam imagens (em base64), então só eles aceitam um corpo grande.
COM_IMAGEM = ("/pedir", "/ajustar")


def listas_com_avanco():
    e = json.loads(estado.ARQUIVO.read_text()) if estado.ARQUIVO.exists() else estado.vazio()
    avanco = estado.sem_desfeitas(estado.semear(e)["avanco"])
    listas = ideias.marcar(ideias.listas(), avanco)
    for lista in listas:
        if lista["concluida"]:
            lista["duracao"] = ideias.duracao(lista, avanco[lista["id"]])
    return listas


def na_branch_do_terminal():
    """O terminal está numa construção: entre um agente e outro, só a branch mostra isso."""
    try:
        branch = ideias.git("branch", "--show-current").strip()
    except (OSError, subprocess.SubprocessError):
        return False
    return branch.startswith("pandorinha/") and not branch.startswith("pandorinha/painel-")


OCUPADO = "Começar indisponível: já há uma demanda em andamento. Termine ou descarte antes."
NA_BRANCH = ("Começar indisponível: o projeto está numa branch do terminal. "
             "Se o pedido de lá já terminou, volte para a main (git switch main).")
# Só falta o merge, que é da pessoa: o pedido do terminal já terminou.
SO_O_MERGE = (obra.VEZ_DO_MERGE, obra.VEZ_AO_GUARDAR["lista"], obra.VEZ_AO_GUARDAR["ideia"],
              obra.VEZ_AO_GUARDAR["remover"])


def conferir_terminal_livre():
    """O mesmo critério da tela para um pedido do terminal em andamento.
    O que é do próprio painel quem recusa é o pedido.conferir_livre."""
    try:
        e = json.loads(estado.ARQUIVO.read_text()) if estado.ARQUIVO.exists() else estado.vazio()
        if not e.get("pedido"):
            return
        vez = e.get("aguardando")
        ocupado = bool(
            (vez and vez not in SO_O_MERGE) or e.get("planejando")
            or any(a.get("desde") or any(t["inicio"] and not t["fim"] and not t.get("parada") for t in a["tarefas"])
                   for a in e["agentes"].values()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        raise pedido.Recusado("Não consegui ler o andamento do terminal.")
    if ocupado:
        raise pedido.Recusado(OCUPADO)
    if na_branch_do_terminal():
        raise pedido.Recusado(NA_BRANCH)


def comecar_item(nome, com_senha):
    """Pede o plano de um item do Backlog, como o Pedir: nada é construído."""
    try:
        nomes = [x["nome"] for x in ideias.backlog()]
    except (OSError, subprocess.SubprocessError):
        raise pedido.Recusado("Não comecei: não consegui ler os marcos.")
    if nome not in nomes:
        raise pedido.Recusado("Não comecei: esse item já não está no Backlog. Recarregue o painel.")
    pedido.pedir(nome, com_senha, item=nome)


def mensagens(situacao):
    """A conversa da demanda atual. Pedido do terminal fica só com o resumo."""
    if situacao == "terminal":
        return []
    d = conversa.ler()
    if situacao == "livre":
        # Depois do merge ela continua à vista, até outra demanda (do painel ou do terminal).
        try:
            registrado = json.loads(estado.ARQUIVO.read_text())["pedido"]
        except (OSError, ValueError, KeyError, TypeError):
            return []
        if d["andamento"] != registrado:
            return []
    return d["mensagens"]


class Quieto(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def com_senha(self):
        return secrets.compare_digest(self.headers.get("X-Senha", "").encode(), SENHA.encode())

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

    def enviar_bytes(self, corpo, tipo):
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_HEAD(self):
        self.send_error(405)

    def do_GET(self):
        if not self.endereco_do_painel():
            return self.send_error(403)
        caminho = self.path.split("?")[0]
        if caminho.startswith(ANEXOS):
            # Imagem anexada: só para a tela com senha.
            if not self.com_senha():
                return self.send_error(403)
            try:
                tipo, corpo = anexos.ler(caminho.removeprefix(ANEXOS))
            except anexos.Recusada:
                return self.send_error(404)
            return self.enviar_bytes(corpo, tipo)
        if caminho == "/pedido.json":
            s = obra.situacao() or pedido.situacao()
            if s["situacao"] == "aprovado":
                s["entregas"] = obra.candidatas()
            if s["situacao"] == "entregue":
                s["merge"] = ciclo.visao(s)
            if s["situacao"] == "livre":
                s["entregue"] = ciclo.no_ar()
                s["na_branch"] = na_branch_do_terminal()
            s["conversa"] = mensagens(s["situacao"])
            s["fila_de_tarefas"] = fila.visao()
            return self.responder({**s, "chave": CHAVE, "versao": VERSAO})
        if caminho in ("/", "/index.html"):
            return self.enviar_bytes(TELA, "text/html; charset=utf-8")
        # Nenhum outro arquivo do projeto é servido.
        if caminho == "/dados/estado.json" or caminho in FOTOS:
            try:
                corpo = (estado.DADOS / caminho.removeprefix("/dados/")).read_bytes()
            except OSError:
                return self.send_error(404)
            return self.enviar_bytes(corpo, "image/png" if caminho in FOTOS else "application/json; charset=utf-8")
        if caminho == "/consumo.json":
            try:
                dados = consumo.visao()
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                return self.send_error(500)  # erro não pode parecer "sem consumo"
            return self.responder(dados)
        if caminho not in ("/ideias.json", "/marcos.json"):
            return self.send_error(404)
        try:
            dados = listas_com_avanco() if caminho == "/ideias.json" else \
                {"backlog": ideias.backlog(), "construidos": ideias.construidos()}
        except (OSError, ValueError, subprocess.SubprocessError):
            # Erro não pode parecer "nenhuma lista".
            return self.send_error(500)
        self.responder(dados)

    def do_POST(self):
        if not (self.endereco_do_painel()
                and self.headers.get("Origin") == f"http://{self.headers.get('Host')}"
                and self.headers.get("Content-Type") == "application/json"
                and secrets.compare_digest(self.headers.get("X-Chave", "").encode(), CHAVE.encode())):
            return self.responder({"motivo": "Pedido recusado: recarregue o painel e tente de novo."}, 403)
        com_senha = self.com_senha()
        if self.path in COM_SENHA and not com_senha:
            return self.responder({"motivo": "Sem a senha: abra o painel pelo endereço mostrado no terminal."}, 403)
        try:
            tamanho = int(self.headers.get("Content-Length", ""))
            limite = 8 * pedido.MAXIMO
            if self.path in COM_IMAGEM:
                limite += anexos.MAXIMO * (anexos.TAMANHO * 4 // 3 + 8)
            if not 0 < tamanho <= limite:
                return self.responder({"motivo": "Pedido grande demais ou vazio."}, 413)
            dados = json.loads(self.rfile.read(tamanho))
            imagens = [dados["imagens"]] if dados.get("imagens") else []
            if self.path == "/pedir":
                pedido.pedir(dados.get("texto"), com_senha, *imagens)
                ciclo.esquecer()
            elif self.path == "/ajustar":
                pedido.ajustar(dados.get("id"), dados.get("texto"), com_senha, *imagens)
            elif self.path == "/aprovar":
                pedido.aprovar(dados.get("id"))
            elif self.path == "/construir":
                obra.construir(dados.get("id"), dados.get("lista"))
            elif self.path == "/guardar-lista":
                obra.guardar_lista(dados.get("id"))
            elif self.path == "/guardar-ideia":
                if imagens:
                    raise pedido.Recusado("O Backlog guarda só texto: nada foi guardado.")
                conferir_terminal_livre()
                obra.guardar_ideia(dados.get("texto"))
                ciclo.esquecer()
            elif self.path == "/comecar-item":
                conferir_terminal_livre()
                comecar_item(dados.get("nome"), com_senha)
                ciclo.esquecer()
            elif self.path == "/remover-item":
                conferir_terminal_livre()
                obra.remover_itens(dados["itens"] if "itens" in dados else [dados])
                ciclo.esquecer()
            elif self.path == "/fila":
                fila.comecar(dados.get("itens"), conferir_terminal_livre)
                ciclo.esquecer()
            elif self.path == "/fila-continuar":
                fila.continuar(dados.get("id"), conferir_terminal_livre)
            elif self.path == "/fila-pular":
                fila.pular(dados.get("id"), conferir_terminal_livre)
            elif self.path == "/fila-tirar":
                fila.tirar(dados.get("id"), dados.get("nome"))
            elif self.path == "/fila-encerrar":
                fila.encerrar(dados.get("id"))
            elif self.path == "/comecar":
                conferir_terminal_livre()
                obra.comecar(dados.get("lista"))
                ciclo.esquecer()
            elif self.path == "/desfazer":
                conferir_terminal_livre()
                obra.desfazer(dados.get("numero"))
                ciclo.esquecer()
            elif self.path == "/orcamento":
                try:
                    orcamento.definir(dados.get("valor"))
                except ValueError as motivo:
                    raise pedido.Recusado(str(motivo))
            elif self.path in ("/corte-aplicar", "/corte-manter", "/corte-desfazer"):
                try:
                    if self.path == "/corte-aplicar":
                        consumo.aplicar_corte(dados.get("nome"))
                    else:
                        consumo.encerrar_corte("mantido" if self.path == "/corte-manter" else "desfeito")
                except ValueError as motivo:
                    raise pedido.Recusado(str(motivo))
            elif self.path == "/atualizar":
                ciclo.tentar(dados.get("id"))
            elif self.path == "/tentar":
                obra.tentar(dados.get("id"))
            elif self.path == "/cancelar":
                obra.cancelar(dados.get("id"))
            elif self.path in ("/encerrar", "/descartar"):
                da_fila = fila.da_fila()
                (obra.encerrar if self.path == "/encerrar" else pedido.descartar)(dados.get("id"))
                fila.saiu(da_fila)
            else:
                return self.send_error(404)
        except pedido.Recusado as motivo:
            return self.responder({"motivo": str(motivo)}, 409)
        except (OSError, ValueError, AttributeError):
            return self.responder({"motivo": "Não consegui fazer isso agora."}, 500)
        self.responder({})


def desligar(*_):
    raise KeyboardInterrupt


HERDAR = "--senha-fd="


def herdar_senha(args):
    """Quando o painel religa sozinho, a senha passa por um canal só entre os dois: assim a aba
    continua autorizada sem a senha ir para disco, ambiente ou linha de comando."""
    for arg in args:
        if arg.startswith(HERDAR):
            with os.fdopen(int(arg.removeprefix(HERDAR))) as canal:
                return canal.read()
    return ""


def religar():
    """Troca este processo pelo da versão nova, no mesmo terminal."""
    leitura, escrita = os.pipe()
    os.write(escrita, SENHA.encode())
    os.close(escrita)
    os.set_inheritable(leitura, True)
    print("Merge confirmado: religando o painel com a versão nova.", flush=True)
    os.execv(sys.executable, [sys.executable, str(Path(__file__).resolve()), f"{HERDAR}{leitura}"])


def main():
    global SENHA
    herdada = herdar_senha(sys.argv[1:])  # só há quando o painel religou sozinho
    SENHA = herdada or SENHA
    pasta = str(Path(__file__).resolve().parent)
    # Fechar o terminal também encerra o planejamento e a construção em andamento.
    signal.signal(signal.SIGTERM, desligar)
    signal.signal(signal.SIGHUP, desligar)
    atualizado = threading.Event()
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", 8765), partial(Quieto, directory=pasta))

        def sair_para_religar():
            atualizado.set()
            servidor.shutdown()

        ciclo.ao_religar = sair_para_religar
        entrou = ciclo.ao_ligar()
        pedido.restaurar()
        fila.ao_ligar(entrou, bool(herdada), conferir_terminal_livre)
        print(f"Painel em http://localhost:8765/#{SENHA}  (Ctrl+C para parar)\n"
              "Abra por este endereço: ele leva a senha para construir e guardar.", flush=True)
        threading.Thread(target=ciclo.vigiar, daemon=True).start()
        servidor.serve_forever()
    except KeyboardInterrupt:
        atualizado.clear()  # a pessoa mandou parar: não religa
    finally:
        pedido.encerrar()
        obra.desligar()
    if atualizado.is_set():
        servidor.server_close()
        religar()


if __name__ == "__main__":
    main()

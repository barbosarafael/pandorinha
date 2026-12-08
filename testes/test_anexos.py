"""Imagens anexadas ao pedido. Claude e gh são falsos: nada gasta consumo nem toca em painel/dados/."""
import base64, http.client, json, sys, threading, unittest
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
sys.path.insert(0, str(RAIZ / "testes"))
import anexos, conversa, obra, pedido, servidor
import test_obra, test_pedido

PNG = b"\x89PNG\r\n\x1a\n imagem de teste"
B64 = base64.b64encode(PNG).decode()


def guardadas():
    return sorted(x.name for x in anexos.pasta().iterdir()) if anexos.pasta().exists() else []


class Planejamento(test_pedido.Base):
    def pronto(self, imagens=(B64,)):
        pedido.pedir("quero um botão", True, list(imagens))
        return self.terminar()

    def blocos(self):
        return json.loads(self.chamada()["entrada"])["message"]["content"]

    def test_planejador_recebe_as_imagens_no_pedido_e_no_ajuste(self):
        s = self.pronto()
        self.assertEqual((s["situacao"], s["texto"]), ("pronto", "PLANO completo"))
        self.assertIn("--input-format=stream-json", self.chamada()["args"])
        self.assertIn("--tools=Read,Glob,Grep", self.chamada()["args"])
        self.assertEqual(self.blocos()[0]["source"], {"type": "base64", "media_type": "image/png", "data": B64})
        self.assertEqual(conversa.ler()["mensagens"][0]["imagens"], s["imagens"])
        pedido.ajustar(s["id"], "outra cor", True, [B64])
        s = self.terminar()
        self.assertEqual([x["type"] for x in self.blocos()], ["image", "image", "text"])
        self.assertEqual(guardadas(), sorted(s["imagens"]))

    def test_recusas_com_motivo_sem_guardar_nada(self):
        for imagens, com_senha, trecho in (
                ([B64] * 4, True, "No máximo 3"), ([base64.b64encode(b"texto").decode()], True, "não é uma imagem"),
                (["!!"], True, "Não consegui ler"), ([B64], False, "senha"),
                ([base64.b64encode(PNG + bytes(anexos.TAMANHO)).decode()], True, "grande demais")):
            with self.subTest(trecho=trecho), self.assertRaisesRegex(pedido.Recusado, trecho):
                pedido.pedir("um", com_senha, imagens)
        self.assertEqual((guardadas(), pedido.situacao()["situacao"], self.chamada()), ([], "livre", None))
        s = self.pronto([B64] * 2)
        with self.assertRaisesRegex(pedido.Recusado, "No máximo 3"):
            pedido.ajustar(s["id"], "x", True, [B64] * 2)
        self.assertEqual(len(guardadas()), 2)

    def test_limite_de_pixels_em_cada_formato(self):
        def le(n, tamanho, ordem="little"):
            return n.to_bytes(tamanho, ordem)
        formatos = {
            "png": lambda w: b"\x89PNG\r\n\x1a\n" + le(13, 4, "big") + b"IHDR" + le(w, 4, "big") + le(1, 4, "big"),
            "gif": lambda w: b"GIF89a" + le(w, 2) + le(1, 2),
            "jpg": lambda w: (b"\xff\xd8\xff\xe0\x00\x04ab\xff\xc2\x00\x0b\x08"
                              + le(1, 2, "big") + le(w, 2, "big") + bytes(4)),
            "webp VP8X": lambda w: b"RIFF0000WEBPVP8X" + bytes(8) + le(w - 1, 3) + le(0, 3),
            "webp VP8": lambda w: b"RIFF0000WEBPVP8 " + bytes(10) + le(w, 2) + le(1, 2),
            "webp VP8L": lambda w: b"RIFF0000WEBPVP8L" + bytes(5) + le(w - 1, 4),
        }
        for nome, imagem in formatos.items():
            with self.subTest(nome=nome):
                self.assertEqual(len(anexos.conferir([base64.b64encode(imagem(8000)).decode()])), 1)
                with self.assertRaisesRegex(anexos.Recusada, "8000 pixels"):
                    anexos.conferir([base64.b64encode(imagem(8001)).decode()])

    def test_sobrevive_a_religar_e_some_ao_cancelar(self):
        for aprovar in (False, True):
            with self.subTest(aprovar=aprovar):
                s = self.pronto()
                if aprovar:
                    pedido.aprovar(s["id"])
                pedido.encerrar()
                pedido.restaurar()
                self.assertEqual(pedido.situacao()["imagens"], s["imagens"])
                self.assertEqual(guardadas(), s["imagens"])
                pedido.descartar(s["id"])
                self.assertEqual(guardadas(), [])

    def test_ajuste_que_falha_descarta_so_as_imagens_dele_e_avisa(self):
        antes = self.pronto()
        self.modo("falha")
        pedido.ajustar(antes["id"], "x", True, [B64])
        s = self.terminar()
        self.assertEqual((s["imagens"], guardadas()), (antes["imagens"], antes["imagens"]))
        self.assertIn("anexe de novo", s["motivo"])

    def test_imagem_sumida_nao_segue_em_silencio(self):
        s = self.pronto()
        anexos.apagar()
        pedido.ajustar(s["id"], "x", True)
        self.assertIn("não está mais neste computador", self.terminar()["motivo"])


class Construcao(test_obra.Projeto):
    def preparar(self):
        self.nome, = anexos.guardar([("png", PNG)])
        pedido.arquivo_aprovado().write_text(json.dumps(
            {"id": "p1", "pedido": "quero um botão", "texto": "PLANO completo", "imagens": [self.nome]}))

    def vistas(self):
        return [(c["papel"], isinstance(c["entrada"], list) and c["entrada"][0]["source"]["data"] == B64)
                for c in self.chamadas()]

    def test_construtor_e_revisor_veem_e_encerrar_apaga(self):
        self.preparar()
        obra.construir("p1")
        s = self.ate_o_fim()
        self.assertEqual(s["situacao"], "entregue", s["motivo"])
        self.assertEqual(self.vistas(), [("construtor", True), ("revisor", True), ("seguranca", False)])
        self.assertNotIn(self.nome, self.git("log", "--all", "--name-only"))
        self.assertNotIn(self.nome, "".join(self.prs()))
        self.assertEqual(guardadas(), [self.nome])
        obra.encerrar(s["id"])
        self.assertEqual(guardadas(), [])

    def test_tentar_de_novo_depois_de_religar_ainda_ve(self):
        self.preparar()
        self.modo("falha")
        obra.construir("p1")
        s = self.ate_o_fim()
        self.assertEqual(s["situacao"], "falhou")
        obra.atual = None  # como um painel religado
        self.modo("ok")
        obra.tentar(s["id"])
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")
        self.assertEqual(self.vistas()[1:3], [("construtor", True), ("revisor", True)])

    def test_sem_a_imagem_nao_comeca(self):
        self.preparar()
        anexos.apagar()
        with self.assertRaisesRegex(pedido.Recusado, "não está mais"):
            obra.construir("p1")
        self.assertEqual(self.chamadas(), [])


class Tela(test_pedido.Base):
    def setUp(self):
        super().setUp()
        s = ThreadingHTTPServer(("127.0.0.1", 0), partial(servidor.Quieto, directory=str(self.pasta)))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.host = f"127.0.0.1:{s.server_port}"
        self.porta = s.server_port

    def chamar(self, metodo, caminho, corpo=None, **cabecalhos):
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=5)
        self.addCleanup(c.close)
        c.request(metodo, caminho, corpo, {"Host": self.host, **cabecalhos})
        r = c.getresponse()
        return r.status, r.read()

    def test_so_a_tela_com_senha_envia_e_ve(self):
        certos = {"Origin": f"http://{self.host}", "Content-Type": "application/json", "X-Chave": servidor.CHAVE}
        corpo = json.dumps({"texto": "oi", "imagens": [base64.b64encode(PNG + bytes(100_000)).decode()]})
        status, resposta = self.chamar("POST", "/pedir", corpo, **certos)
        self.assertEqual(status, 409)
        self.assertIn("senha", json.loads(resposta)["motivo"])
        self.assertEqual(guardadas(), [])
        self.assertEqual(self.chamar("POST", "/pedir", corpo, **certos, **{"X-Senha": servidor.SENHA})[0], 200)
        self.terminar()
        nome, = guardadas()
        for cabecalhos in ({}, {"X-Senha": "errada"}):
            self.assertEqual(self.chamar("GET", f"/anexos/{nome}", **cabecalhos)[0], 403)
        self.assertEqual(self.chamar("GET", f"/dados/anexos/{nome}")[0], 404)
        senha = {"X-Senha": servidor.SENHA}
        self.assertEqual(self.chamar("GET", f"/anexos/{nome}", **senha), (200, PNG + bytes(100_000)))
        self.assertEqual(self.chamar("GET", "/anexos/../conta.json", **senha)[0], 404)


if __name__ == "__main__":
    unittest.main()

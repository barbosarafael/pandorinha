"""Pedido pelo painel. O Claude é falso: nada aqui gasta consumo nem toca em painel/dados/."""
import http.client, json, os, sys, tempfile, threading, time, unittest
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "painel"))
import estado, pedido, servidor

CONTA = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "subscriptionType": "pro"}
FALSO = """#!{python}
import json, sys, time
from pathlib import Path
aqui = Path(__file__).parent
if sys.argv[1:3] == ["auth", "status"]:
    print((aqui / "conta.json").read_text())
    sys.exit()
(aqui / "chamada.json").write_text(json.dumps({{"args": sys.argv[1:], "entrada": sys.stdin.read()}}))
modo = (aqui / "modo").read_text()
if modo == "demora":
    time.sleep(60)
if modo == "falha":
    sys.exit("limite de uso atingido")
print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": "PLANO completo"}}))
"""


class Base(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        falso = self.pasta / "claude"
        falso.write_text(FALSO.format(python=sys.executable))
        falso.chmod(0o755)
        self.conta(**CONTA)
        self.modo("ok")
        self.falso(pedido, "CLAUDE", new=str(falso))
        self.falso(pedido, "GERENCIADAS", new=self.pasta)
        self.falso(estado, "DADOS", new=self.pasta)
        self.falso(estado, "ARQUIVO", new=self.pasta / "estado.json")
        limpo = {k: v for k, v in os.environ.items() if not k.startswith(pedido.VARIAVEIS)}
        limpo["CLAUDE_CONFIG_DIR"] = str(self.pasta / "config")
        ambiente = mock.patch.dict(os.environ, limpo, clear=True)
        ambiente.start()
        self.addCleanup(ambiente.stop)
        self.addCleanup(pedido.encerrar)

    def falso(self, alvo, nome, **opcoes):
        p = mock.patch.object(alvo, nome, **opcoes)
        self.addCleanup(p.stop)
        return p.start()

    def conta(self, **dados):
        (self.pasta / "conta.json").write_text(json.dumps(dados))

    def modo(self, modo):
        (self.pasta / "modo").write_text(modo)

    def chamada(self):
        arquivo = self.pasta / "chamada.json"
        return json.loads(arquivo.read_text()) if arquivo.exists() else None

    def esperar(self, condicao):
        limite = time.monotonic() + 10
        while not condicao():
            self.assertLess(time.monotonic(), limite, "demorou demais")
            time.sleep(0.02)

    def terminar(self):
        self.esperar(lambda: pedido.situacao()["situacao"] != "planejando")
        return pedido.situacao()


class Planejar(Base):
    def test_plano_completo_so_com_leitura(self):
        pedido.pedir("quero um botão")
        s = self.terminar()
        self.assertEqual((s["situacao"], s["texto"]), ("pronto", "PLANO completo"))
        args = self.chamada()["args"]
        self.assertIn("--tools=Read,Glob,Grep", args)
        self.assertIn("--strict-mcp-config", args)
        self.assertIn("--permission-mode=dontAsk", args)
        self.assertNotIn("--dangerously-skip-permissions", args)
        self.assertIn("quero um botão", self.chamada()["entrada"])
        self.assertFalse((self.pasta / "estado.json").exists())

    def test_segundo_pedido_recusado_ate_descartar(self):
        pedido.pedir("um")
        for _ in ("planejando ou pronto", "pronto"):
            with self.assertRaisesRegex(pedido.Recusado, "Já há um pedido"):
                pedido.pedir("dois")
            self.terminar()
        pedido.descartar(pedido.situacao()["id"])
        self.assertEqual(pedido.situacao()["situacao"], "livre")

    def test_descartar_encerra_o_planejamento(self):
        self.modo("demora")
        pedido.pedir("um")
        self.esperar(self.chamada)
        processo = pedido.atual["processo"]
        pedido.descartar(pedido.situacao()["id"])
        self.assertIsNotNone(processo.wait(timeout=5))
        self.assertEqual(pedido.situacao()["situacao"], "livre")

    def test_demora_demais_e_falha_mostram_motivo_e_tem_saida(self):
        self.falso(pedido, "LIMITE", new=0.5)
        for modo, motivo in (("demora", "passou de"), ("falha", "limite de uso atingido")):
            with self.subTest(modo=modo):
                self.modo(modo)
                pedido.pedir("um")
                s = self.terminar()
                self.assertEqual(s["situacao"], "falhou")
                self.assertIn(motivo, s["motivo"])
                pedido.descartar(s["id"])
                self.assertEqual(pedido.situacao()["situacao"], "livre")

    def test_botao_antigo_nao_descarta_pedido_novo(self):
        pedido.pedir("um")
        with self.assertRaises(pedido.Recusado):
            pedido.descartar("outro")
        with self.assertRaises(pedido.Recusado):
            pedido.descartar("terminal")


class Assinatura(Base):
    def recusa(self, trecho):
        pedido.pedir("um")
        s = self.terminar()
        self.assertEqual(s["situacao"], "falhou")
        self.assertIn(trecho, s["motivo"])
        self.assertIsNone(self.chamada())
        pedido.descartar(s["id"])

    def test_outra_forma_de_conexao(self):
        for troca in ({"loggedIn": False}, {"authMethod": "api_key"}, {"apiProvider": "bedrock"},
                      {"subscriptionType": None}, {"apiKeySource": "ANTHROPIC_API_KEY"}):
            with self.subTest(troca=troca):
                self.conta(**{**CONTA, **troca})
                self.recusa("assinatura")

    def test_resposta_ilegivel(self):
        (self.pasta / "conta.json").write_text("???")
        self.recusa("não consegui confirmar")

    def test_variavel_de_cobranca(self):
        for nome in ("ANTHROPIC_API_KEY", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_USE_BEDROCK"):
            with self.subTest(nome=nome), mock.patch.dict(os.environ, {nome: "x"}):
                self.recusa(nome)

    def test_ajuste_de_cobranca_ou_ilegivel(self):
        arquivo = self.pasta / "config" / "settings.json"
        arquivo.parent.mkdir()
        for texto, trecho in (('{"apiKeyHelper": "x"}', "apiKeyHelper"),
                              ('{"env": {"ANTHROPIC_AUTH_TOKEN": "x"}}', "ANTHROPIC_AUTH_TOKEN"),
                              ("{", "não consegui ler")):
            with self.subTest(texto=texto):
                arquivo.write_text(texto)
                self.recusa(trecho)


class Terminal(Base):
    def passo(self, cmd, *args):
        estado.gravar(cmd, list(args))

    def relogio(self, evento):
        e = json.loads(estado.ARQUIVO.read_text()) if estado.ARQUIVO.exists() else estado.vazio()
        with mock.patch.object(estado.sys, "stdin") as entrada:
            entrada.read.return_value = json.dumps({"hook_event_name": evento, "agent_type": "planejador"})
            estado.ARQUIVO.write_text(json.dumps(estado.aplicar(e, "relogio", [])))

    def ocupado(self):
        return pedido.situacao()["situacao"] == "terminal"

    def setUp(self):
        super().setUp()
        self.falso(estado, "limpar_fotos")
        self.falso(estado, "merge_da_pr", return_value=None)
        self.falso(estado, "print", new=lambda *a: None, create=True)

    def test_do_inicio_ao_ok_recusa(self):
        for passo in (lambda: self.passo("novo", "do terminal"), lambda: self.relogio("SubagentStart"),
                      lambda: self.relogio("SubagentStop"),
                      lambda: self.passo("aguardar", "aprovar o plano no terminal")):
            passo()
            self.assertTrue(self.ocupado())
            with self.assertRaisesRegex(pedido.Recusado, "terminal"):
                pedido.pedir("um")
        self.passo("liberar")
        self.passo("correcao", "nao")
        self.assertFalse(self.ocupado())

    def test_pr_esperando_merge_nao_bloqueia(self):
        self.passo("novo", "x")
        self.passo("aguardar", "revisar e fazer o merge da PR")
        self.assertFalse(self.ocupado())

    def test_cancelar_e_interromper_liberam(self):
        self.passo("novo", "x")
        self.passo("liberar")
        self.assertFalse(self.ocupado())
        self.relogio("SubagentStart")
        self.passo("interrompido", "planejador")
        self.assertFalse(self.ocupado())

    def test_descartar_libera(self):
        for preparar in (lambda: self.relogio("SubagentStart"),
                         lambda: self.passo("aguardar", "aprovar o plano no terminal")):
            preparar()
            pedido.descartar("terminal")
            self.assertFalse(self.ocupado())

    def test_andamento_ilegivel_recusa(self):
        estado.ARQUIVO.write_text("{")
        with self.assertRaisesRegex(pedido.Recusado, "Não consegui ler"):
            pedido.pedir("um")


class SoOPainel(Base):
    def setUp(self):
        super().setUp()
        self.pedir = self.falso(pedido, "pedir")
        s = ThreadingHTTPServer(("127.0.0.1", 0), partial(servidor.Quieto, directory=str(self.pasta)))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.porta = s.server_port
        self.host = f"127.0.0.1:{self.porta}"

    def chamar(self, metodo, caminho, corpo=None, **cabecalhos):
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=5)
        self.addCleanup(c.close)
        c.request(metodo, caminho, corpo, {"Host": self.host, **cabecalhos})
        r = c.getresponse()
        return r.status, r.read()

    def certos(self):
        return {"Origin": f"http://{self.host}", "Content-Type": "application/json", "X-Chave": servidor.CHAVE}

    def test_a_tela_envia(self):
        status, corpo = self.chamar("GET", "/pedido.json")
        self.assertEqual((status, json.loads(corpo)["chave"]), (200, servidor.CHAVE))
        self.assertEqual(self.chamar("POST", "/pedir", '{"texto": "oi"}', **self.certos())[0], 200)
        self.pedir.assert_called_once_with("oi")

    def test_o_resto_e_recusado(self):
        for troca in ({"Origin": "http://outro.exemplo"}, {"Origin": "null"}, {"X-Chave": "errada"},
                      {"Content-Type": "text/plain"}, {"Host": "outro.exemplo"}):
            with self.subTest(troca=troca):
                self.assertEqual(self.chamar("POST", "/pedir", '{"texto": "oi"}', **{**self.certos(), **troca})[0], 403)
        self.assertEqual(self.chamar("GET", "/pedido.json", Host="outro.exemplo")[0], 403)
        self.pedir.assert_not_called()

    def test_recusa_chega_com_o_motivo(self):
        self.pedir.side_effect = pedido.Recusado("já há um")
        status, corpo = self.chamar("POST", "/pedir", '{"texto": "oi"}', **self.certos())
        self.assertEqual((status, json.loads(corpo)["motivo"]), (409, "já há um"))


if __name__ == "__main__":
    unittest.main()

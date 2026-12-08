"""Pedido pelo painel. O Claude é falso: nada aqui gasta consumo nem toca em painel/dados/."""
import http.client, json, os, sys, tempfile, threading, time, unittest
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "painel"))
import conversa, estado, pedido, servidor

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
plano = (aqui / "plano")
texto = plano.read_text() if plano.exists() else "PLANO completo"
print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": texto}}))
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


class Decidir(Base):
    def plano(self, texto="PLANO completo"):
        (self.pasta / "plano").write_text(texto)

    def pronto(self, texto="PLANO completo"):
        self.plano(texto)
        pedido.pedir("quero um botão")
        return self.terminar()

    def guardado(self):
        return pedido.arquivo_aprovado().exists()

    def test_ajustar_leva_tudo_e_traz_novo_plano(self):
        antes = self.pronto()
        self.plano("PLANO novo")
        pedido.ajustar(antes["id"], "botão azul")
        depois = self.terminar()
        for trecho in ("quero um botão", "PLANO completo", "botão azul"):
            self.assertIn(trecho, self.chamada()["entrada"])
        self.assertEqual((depois["situacao"], depois["texto"], depois["motivo"]), ("pronto", "PLANO novo", ""))
        # Tela antiga não aprova nem ajusta o plano novo.
        for acao in (lambda: pedido.aprovar(antes["id"]), lambda: pedido.ajustar(antes["id"], "x")):
            with self.assertRaises(pedido.Recusado):
                acao()
        self.assertFalse(self.guardado())

    def test_ajuste_que_falha_mantem_o_plano(self):
        antes = self.pronto()
        self.modo("falha")
        pedido.ajustar(antes["id"], "outra cor")
        depois = self.terminar()
        self.assertEqual((depois["situacao"], depois["texto"], depois["id"]), ("pronto", antes["texto"], antes["id"]))
        self.assertIn("limite de uso atingido", depois["motivo"])

    def test_durante_o_ajuste_nao_aprova_e_cancelar_encerra(self):
        s = self.pronto()
        self.modo("demora")
        (self.pasta / "chamada.json").unlink()
        pedido.ajustar(s["id"], "outra cor")
        self.esperar(self.chamada)
        with self.assertRaises(pedido.Recusado):
            pedido.aprovar(s["id"])
        processo = pedido.atual["processo"]
        pedido.descartar(s["id"])
        self.assertIsNotNone(processo.wait(timeout=5))
        self.assertEqual(pedido.situacao()["situacao"], "livre")

    def test_ajuste_vazio_recusado(self):
        s = self.pronto()
        with self.assertRaisesRegex(pedido.Recusado, "o que mudar"):
            pedido.ajustar(s["id"], "  ")

    def test_cancelar_nao_deixa_nada(self):
        antes = set(self.pasta.iterdir())
        s = self.pronto()
        pedido.descartar(s["id"])
        self.assertEqual(pedido.situacao()["situacao"], "livre")
        self.assertFalse(self.guardado())
        self.assertFalse(estado.ARQUIVO.exists())
        self.assertEqual({p.name for p in set(self.pasta.iterdir()) - antes}, {"plano", "chamada.json"})

    def test_ok_registra_uma_vez_sem_iniciar_nada_nem_mudar_o_placar(self):
        e = estado.vazio()
        e["placar"]["seguidos"] = 3
        estado.ARQUIVO.write_text(json.dumps(e))
        andamento = estado.ARQUIVO.read_text()
        s = self.pronto()
        self.assertFalse(self.guardado())
        with self.assertRaises(pedido.Recusado):
            pedido.aprovar("outro")
        (self.pasta / "chamada.json").unlink()
        with mock.patch.object(pedido.subprocess, "Popen") as popen, mock.patch.object(pedido.subprocess, "run") as run:
            pedido.aprovar(s["id"])
            with self.assertRaises(pedido.Recusado):
                pedido.aprovar(s["id"])
        popen.assert_not_called()
        run.assert_not_called()
        self.assertIsNone(self.chamada())
        self.assertEqual(estado.ARQUIVO.read_text(), andamento)
        a = pedido.situacao()
        self.assertEqual((a["situacao"], a["pedido"], a["texto"]), ("aprovado", "quero um botão", "PLANO completo"))

    def test_aprovado_sobrevive_a_religar_ate_descartar(self):
        s = self.pronto()
        pedido.aprovar(s["id"])
        pedido.encerrar()
        self.assertIsNone(pedido.atual)
        self.assertEqual(pedido.situacao()["situacao"], "aprovado")
        with self.assertRaisesRegex(pedido.Recusado, "aprovado"):
            pedido.pedir("outro")
        for ident in ("outro", "terminal"):
            with self.assertRaises(pedido.Recusado):
                pedido.descartar(ident)
        pedido.descartar(s["id"])
        self.assertEqual(pedido.situacao()["situacao"], "livre")
        self.assertFalse(self.guardado())

    def test_aprovacao_ilegivel_nao_libera_sozinha(self):
        pedido.arquivo_aprovado().write_text("{")
        self.assertEqual(pedido.situacao()["situacao"], "falhou")
        with self.assertRaises(pedido.Recusado):
            pedido.pedir("um")
        pedido.descartar("ilegivel")
        self.assertEqual(pedido.situacao()["situacao"], "livre")

    def test_correcao_avisa_e_aceita_ok(self):
        s = self.pronto("**Correção de algo já entregue:** o placar do M1 zera.\n**Problema:** x")
        self.assertEqual((s["correcao"], s["bloqueio"]), (True, ""))
        pedido.aprovar(s["id"])
        self.assertFalse(estado.ARQUIVO.exists())

    def test_ok_de_plano_nao_vale_para_lista_nem_fora_do_marco(self):
        for texto, trecho in (("**Ideia grande:** muito.\n1. a", "Ideia grande"),
                              ("**Fora do marco atual:** não ajuda.", "fora do marco")):
            with self.subTest(trecho=trecho):
                s = self.pronto(texto)
                self.assertIn(trecho, s["bloqueio"])
                with self.assertRaisesRegex(pedido.Recusado, trecho):
                    pedido.aprovar(s["id"])
                self.assertFalse(self.guardado())
                pedido.descartar(s["id"])

    def test_aprovacao_fica_fora_do_git(self):
        raiz = Path(__file__).resolve().parent.parent
        self.assertIn("painel/dados/", (raiz / ".gitignore").read_text().splitlines())
        self.assertEqual(pedido.arquivo_aprovado().parent, estado.DADOS)


class Conversa(Base):
    def falas(self):
        return [(m["quem"], m["texto"]) for m in conversa.ler()["mensagens"]]

    def religar(self):
        pedido.encerrar()
        pedido.restaurar()
        return pedido.situacao()

    def test_pedido_ajustes_e_aprovacao_em_ordem_apos_religar(self):
        pedido.pedir("quero um botão")
        s = self.terminar()
        for ajuste in ("azul", "aprovado"):
            pedido.ajustar(s["id"], ajuste)
            s = self.terminar()
        self.assertFalse(pedido.arquivo_aprovado().exists())  # escrever "aprovado" não aprova
        antes = self.falas()
        depois = self.religar()
        self.assertEqual((depois["situacao"], depois["texto"], depois["id"]), ("pronto", s["texto"], s["id"]))
        self.assertEqual(self.falas(), antes)
        pedido.aprovar(s["id"])
        plano = ("pandorinha", "PLANO completo")
        self.assertEqual(self.falas(), [("eu", "quero um botão"), plano, ("eu", "azul"), plano, ("eu", "aprovado"),
                                        plano, ("eu", "Aprovo o plano.")])
        self.assertFalse(pedido.arquivo_aberto().exists())

    def test_ajuste_que_falha_mostra_o_erro_e_mantem_o_plano(self):
        pedido.pedir("um")
        s = self.terminar()
        self.modo("falha")
        pedido.ajustar(s["id"], "x")
        self.assertEqual(self.terminar()["texto"], s["texto"])
        self.assertIn("Ajuste não aplicado", self.falas()[-1][1])

    def test_desligar_planejando_nao_retoma(self):
        self.modo("demora")
        pedido.pedir("um")
        self.esperar(self.chamada)
        (self.pasta / "chamada.json").unlink()
        s = self.religar()
        self.assertEqual(s["situacao"], "falhou")
        self.assertIn("desligado", self.falas()[-1][1])
        self.assertIsNone(self.chamada())

    def test_cancelar_limpa_e_nova_demanda_comeca_vazia(self):
        pedido.pedir("um")
        pedido.descartar(self.terminar()["id"])
        self.assertEqual(self.falas(), [])
        conversa.dizer("pandorinha", "sobra da anterior")
        pedido.pedir("dois")
        self.terminar()
        self.assertEqual(self.falas()[0], ("eu", "dois"))
        self.assertNotIn(("pandorinha", "sobra da anterior"), self.falas())

    def test_livre_so_mostra_a_conversa_da_ultima_demanda(self):
        conversa.nova("um")
        conversa.andamento("um")
        for registrado, quantas in (("um", 1), ("do terminal", 0)):
            estado.ARQUIVO.write_text(json.dumps({**estado.vazio(), "pedido": registrado}))
            self.assertEqual(len(servidor.mensagens("livre")), quantas)
        self.assertEqual(servidor.mensagens("terminal"), [])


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
        self.pedir.assert_called_once_with("oi", False)

    def test_o_resto_e_recusado(self):
        for troca in ({"Origin": "http://outro.exemplo"}, {"Origin": "null"}, {"X-Chave": "errada"},
                      {"Content-Type": "text/plain"}, {"Host": "outro.exemplo"}):
            with self.subTest(troca=troca):
                self.assertEqual(self.chamar("POST", "/pedir", '{"texto": "oi"}', **{**self.certos(), **troca})[0], 403)
        self.assertEqual(self.chamar("GET", "/pedido.json", Host="outro.exemplo")[0], 403)
        self.pedir.assert_not_called()

    def test_decisoes_chegam_e_so_da_propria_tela(self):
        aprovar, ajustar = self.falso(pedido, "aprovar"), self.falso(pedido, "ajustar")
        for caminho in ("/aprovar", "/ajustar"):
            self.assertEqual(self.chamar("POST", caminho, '{"id": "a"}', **{**self.certos(), "X-Chave": "errada"})[0], 403)
        aprovar.assert_not_called()
        ajustar.assert_not_called()
        self.chamar("POST", "/aprovar", '{"id": "a"}', **self.certos())
        self.chamar("POST", "/ajustar", '{"id": "a", "texto": "b"}', **self.certos())
        aprovar.assert_called_once_with("a")
        ajustar.assert_called_once_with("a", "b", False)

    def test_recusa_chega_com_o_motivo(self):
        self.pedir.side_effect = pedido.Recusado("já há um")
        status, corpo = self.chamar("POST", "/pedir", '{"texto": "oi"}', **self.certos())
        self.assertEqual((status, json.loads(corpo)["motivo"]), (409, "já há um"))


if __name__ == "__main__":
    unittest.main()

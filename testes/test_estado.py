"""Relógios e estados do painel. Nada aqui toca em painel/dados/."""
import contextlib, io, json, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "painel"))
import estado

PR = "https://github.com/barbosarafael/pandorinha/pull/7"
COMMIT = "a" * 40


class Base(unittest.TestCase):
    def setUp(self):
        self.agora = 1000.0
        self.falso(estado.time, "time", side_effect=lambda: self.agora)
        self.e = estado.vazio("pedido")
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.dados = Path(pasta.name)
        self.falso(estado, "DADOS", new=self.dados)

    def falso(self, alvo, nome, **opcoes):
        p = mock.patch.object(alvo, nome, **opcoes)
        self.addCleanup(p.stop)
        return p.start()

    def aplicar(self, cmd, *args):
        with contextlib.redirect_stdout(io.StringIO()) as saida:
            self.e = estado.aplicar(self.e, cmd, list(args))
        return saida.getvalue()

    def relogio(self, evento, agente="construtor"):
        entrada = {"hook_event_name": evento, "agent_type": agente}
        with mock.patch.object(estado.sys, "stdin", io.StringIO(json.dumps(entrada))):
            self.aplicar("relogio")

    def agente(self, nome="construtor"):
        return self.e["agentes"][nome]

    def tarefa(self, n=1):
        return self.agente()["tarefas"][n - 1]


class RelogioDoAgente(Base):
    def test_soma_so_o_tempo_rodando(self):
        self.relogio("SubagentStart")
        self.agora += 10
        self.relogio("SubagentStop")
        self.agora += 100
        self.relogio("SubagentStart")
        self.agora += 5
        self.relogio("SubagentStop")
        self.assertEqual(self.agente()["tempo"], 15)
        self.assertIsNone(self.agente()["desde"])

    def test_parar_sem_ter_comecado_nao_soma(self):
        self.relogio("SubagentStop")
        self.assertEqual(self.agente()["tempo"], 0)

    def test_agente_desconhecido_e_ignorado(self):
        antes = json.dumps(self.e)
        self.relogio("SubagentStart", "outro")
        self.assertEqual(json.dumps(self.e), antes)

    def test_pausa_na_vez_da_pessoa_e_retoma(self):
        self.relogio("SubagentStart")
        self.agora += 10
        self.relogio("SubagentStop")
        self.relogio("SubagentStart")  # chamada interrompida: fica aberta
        self.aplicar("aguardar", "aprovar")
        self.assertIsNone(self.agente()["desde"])
        self.agora += 100
        self.aplicar("liberar")
        self.relogio("SubagentStop")
        self.assertEqual(self.agente()["tempo"], 10)
        self.relogio("SubagentStart")
        self.agora += 7
        self.relogio("SubagentStop")
        self.assertEqual(self.agente()["tempo"], 17)


class RelogioDaTarefa(Base):
    def setUp(self):
        super().setUp()
        self.aplicar("tarefas", "construtor", "A")

    def duracao(self):
        return self.tarefa()["fim"] - self.tarefa()["inicio"]

    def test_conta_do_inicio_ao_fim(self):
        self.aplicar("iniciar", "construtor", "1")
        self.agora += 30
        self.aplicar("concluir", "construtor", "1")
        self.assertEqual(self.duracao(), 30)

    def test_para_na_vez_da_pessoa_e_continua_parada_ao_liberar(self):
        self.aplicar("iniciar", "construtor", "1")
        self.agora += 20
        self.aplicar("aguardar", "aprovar")
        self.agora += 50
        self.aplicar("aguardar", "ainda")  # não move o ponto de parada
        self.aplicar("liberar")
        self.agora += 50
        self.assertEqual(self.tarefa()["parada"], 1020)
        self.aplicar("concluir", "construtor", "1")
        self.assertEqual(self.duracao(), 20)

    def test_iniciar_de_novo_retoma_a_contagem(self):
        self.aplicar("iniciar", "construtor", "1")
        self.aplicar("aguardar", "aprovar")
        self.agora += 100
        self.aplicar("liberar")
        self.aplicar("iniciar", "construtor", "1")
        self.assertNotIn("parada", self.tarefa())
        self.agora += 8
        self.aplicar("concluir", "construtor", "1")
        self.assertEqual(self.duracao(), 8)

    def test_concluir_sem_iniciar_dura_zero(self):
        self.aplicar("concluir", "construtor", "1")
        self.assertEqual(self.duracao(), 0)

    def test_aguardar_nao_mexe_em_tarefa_concluida_ou_nao_iniciada(self):
        self.aplicar("tarefas", "construtor", "B")
        self.aplicar("concluir", "construtor", "1")
        self.aplicar("aguardar", "aprovar")
        self.assertNotIn("parada", self.tarefa(1))
        self.assertNotIn("parada", self.tarefa(2))


class Estados(Base):
    def test_novo_zera_tudo(self):
        self.aplicar("tarefas", "construtor", "A")
        self.aplicar("resultado", "construtor", "feito")
        self.aplicar("aguardar", "aprovar")
        self.aplicar("novo", "outro", "pedido")
        self.assertEqual(self.e, {**estado.vazio("outro pedido"), "conta": True})
        self.assertEqual(set(self.e["agentes"]), {"planejador", "construtor", "revisor"})

    def test_tarefas_acumulam_e_devolvem_numero(self):
        self.assertEqual(self.aplicar("tarefas", "construtor", "A", "B"), "1: A\n2: B\n")
        self.assertEqual(self.aplicar("tarefas", "construtor", "C"), "3: C\n")
        self.assertEqual(self.tarefa(3), {"nome": "C", "inicio": None, "fim": None})

    def test_resultado_por_argumento_e_por_entrada(self):
        self.aplicar("resultado", "revisor", "tudo", "certo")
        self.assertEqual(self.agente("revisor")["resultado"], "tudo certo")
        with mock.patch.object(estado.sys, "stdin", io.StringIO("  linha 1\nlinha 2\n")):
            self.aplicar("resultado", "revisor")
        self.assertEqual(self.agente("revisor")["resultado"], "linha 1\nlinha 2")

    def test_aguardar_e_liberar(self):
        self.aplicar("aguardar", "aprovar", "plano")
        self.assertEqual(self.e["aguardando"], "aprovar plano")
        self.aplicar("liberar")
        self.assertEqual(self.e["aguardando"], "")

    def test_comandos_invalidos(self):
        for args in (("inexistente",), ("tarefas", "outro", "A"), ("iniciar", "construtor", "1"),
                     ("concluir", "construtor", "x"), ("resultado",)):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                self.aplicar(*args)


class Entrega(Base):
    def setUp(self):
        super().setUp()
        self.git = self.falso(estado.subprocess, "run")
        self.git.return_value = mock.Mock(returncode=0, stdout="README.md\0painel/estado.py\0")
        self.e["parecer"] = {"pode": True, "commit": COMMIT}
        self.e["visual"] = {"commit": COMMIT}

    def test_visual_de_outro_commit_nao_entrega(self):
        self.e["visual"] = {"commit": "b" * 40}
        self.assertIn("entrega recusada", self.aplicar("entrega", PR, COMMIT))
        self.assertNotIn("entrega", self.e)

    def test_aceita(self):
        self.aplicar("entrega", PR, COMMIT)
        self.assertEqual(self.e["entrega"], {"pr": PR, "commit": COMMIT, "fabrica": ["painel/estado.py"]})

    def test_aceita_sem_conseguir_conferir_arquivos(self):
        self.git.return_value = mock.Mock(returncode=1, stdout="")
        self.aplicar("entrega", PR, COMMIT)
        self.assertIsNone(self.e["entrega"]["fabrica"])

    def test_sem_parecer_favoravel_para_o_commit_nao_entrega(self):
        for parecer in (None, {"pode": False, "commit": COMMIT}, {"pode": True, "commit": "b" * 40}):
            with self.subTest(parecer=parecer):
                self.e["parecer"] = parecer
                self.assertIn("entrega recusada", self.aplicar("entrega", PR, COMMIT))
                self.assertNotIn("entrega", self.e)

    def test_recusada_apaga_a_anterior(self):
        casos = ((), (PR,), (PR, COMMIT, "x"), (PR, "abc123"), (PR, "A" * 40),
                 (PR + "/files", COMMIT), (PR.replace("barbosarafael", "outro"), COMMIT),
                 (PR.replace("/7", "/0"), COMMIT))
        for args in casos:
            with self.subTest(args=args):
                self.aplicar("entrega", PR, COMMIT)
                self.assertIn("entrega recusada", self.aplicar("entrega", *args))
                self.assertNotIn("entrega", self.e)


class Parecer(Base):
    def setUp(self):
        super().setUp()
        git = self.falso(estado.subprocess, "run")
        git.return_value = mock.Mock(returncode=0, stdout=COMMIT + "\n")
        self.e["visual"] = {"situacao": "nada", "motivo": "", "commit": COMMIT}

    def test_visual_de_outro_commit_ou_ausente_nao_vale(self):
        for visual in (None, {"situacao": "ok", "commit": "b" * 40}):
            for args in (("pode",), ("nao", "motivo")):
                with self.subTest(visual=visual, args=args):
                    self.e.update(visual=visual, parecer={"pode": True}, entrega={})
                    self.assertIn("parecer recusado", self.parecer(*args))
                    self.assertNotIn("parecer", self.e)
                    self.assertNotIn("entrega", self.e)

    def parecer(self, *args, mudou="Mudou a tela."):
        with mock.patch.object(estado.sys, "stdin", io.StringIO(mudou)):
            return self.aplicar("parecer", *args)

    def test_pode_aprovar(self):
        self.assertEqual(self.parecer("pode"), "PODE APROVAR\n")
        self.assertEqual(self.e["parecer"], {"pode": True, "motivo": "", "mudou": "Mudou a tela.", "commit": COMMIT})

    def test_nao_aprove_exige_motivo(self):
        self.assertEqual(self.parecer("nao", "falta o botão"), "NÃO APROVE, porque falta o botão\n")
        self.assertFalse(self.e["parecer"]["pode"])
        for args, mudou in ((("nao",), "x"), (("talvez",), "x"), (("pode",), " ")):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                self.parecer(*args, mudou=mudou)
            self.assertNotIn("parecer", self.e)

    def test_nova_imagem_invalida_o_parecer(self):
        self.parecer("pode")
        self.aplicar("visual", "falhou", COMMIT, "sem Chrome")
        self.assertNotIn("parecer", self.e)
        self.assertEqual(self.e["visual"], {"situacao": "falhou", "motivo": "sem Chrome", "commit": COMMIT})

    def test_novo_pedido_apaga_imagens_e_parecer(self):
        (self.dados / "fotos").mkdir()
        (self.dados / "fotos" / "antes.png").write_bytes(b"x")
        self.parecer("pode")
        self.aplicar("novo", "outro")
        self.assertFalse((self.dados / "fotos").exists())
        self.assertNotIn("parecer", self.e)


class Gravacao(Base):
    def test_comandos_sao_gravados_em_pasta_temporaria(self):
        with tempfile.TemporaryDirectory() as pasta:
            dados = Path(pasta) / "dados"
            self.falso(estado, "DADOS", new=dados)
            self.falso(estado, "ARQUIVO", new=dados / "estado.json")
            for argv in (["novo", "pedido"], ["aguardar", "aprovar"]):
                with mock.patch.object(estado.sys, "argv", ["estado.py", *argv]):
                    estado.main()
            salvo = json.loads((dados / "estado.json").read_text())
        self.assertEqual((salvo["pedido"], salvo["aguardando"]), ("pedido", "aprovar"))


if __name__ == "__main__":
    unittest.main()

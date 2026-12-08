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

    def relogio(self, evento, agente="construtor", **extra):
        entrada = {"hook_event_name": evento, "agent_type": agente, **extra}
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

    def test_vez_da_pessoa_guarda_o_tempo_e_retoma(self):
        self.relogio("SubagentStart")
        self.agora += 10
        self.relogio("PreToolUse", agent_id="a1")
        self.agora += 100
        self.aplicar("aguardar", "aprovar")
        self.assertIsNone(self.agente()["desde"])
        self.assertTrue(self.agente()["interrompido"])
        self.assertEqual(self.agente()["tempo"], 10)
        self.aplicar("liberar")
        self.relogio("SubagentStop")  # aviso atrasado não soma nem tira a marca
        self.assertTrue(self.agente()["interrompido"])
        self.relogio("SubagentStart")
        self.assertNotIn("interrompido", self.agente())
        self.agora += 7
        self.relogio("SubagentStop")
        self.assertEqual(self.agente()["tempo"], 17)


class Interrupcao(Base):
    """Agente parado sem o aviso de fim."""

    def setUp(self):
        super().setUp()
        self.aplicar("tarefas", "construtor", "A")
        self.relogio("SubagentStart", agent_id="a1")
        self.aplicar("iniciar", "construtor", "1")
        self.agora += 10
        self.relogio("PostToolUse", agent_id="a1")
        self.agora += 500  # parado, esperando

    def conferir_parado(self):
        ag = self.agente()
        self.assertEqual((ag["tempo"], ag["desde"], ag.get("interrompido")), (10, None, True))
        self.assertEqual(self.tarefa()["parada"] - self.tarefa()["inicio"], 10)

    def test_ensaio_b_roda_de_novo_e_soma_sem_a_espera(self):
        self.relogio("SubagentStart", agent_id="a2")
        self.assertNotIn("interrompido", self.agente())
        self.aplicar("iniciar", "construtor", "1")
        self.agora += 5
        self.aplicar("concluir", "construtor", "1")
        self.relogio("SubagentStop", agent_id="a2")
        self.assertEqual(self.agente()["tempo"], 15)
        self.assertEqual(self.tarefa()["fim"] - self.tarefa()["inicio"], 15)

    def test_aviso_do_coordenador(self):
        self.aplicar("interrompido", "construtor")
        self.conferir_parado()
        self.agora += 100
        self.aplicar("interrompido", "construtor")  # repetido não muda nada
        self.conferir_parado()

    def test_coordenador_marca_mesmo_com_o_relogio_ja_fechado(self):
        self.relogio("SubagentStop", agent_id="a1")
        self.aplicar("interrompido", "construtor")
        self.assertTrue(self.agente()["interrompido"])
        self.assertIn("parada", self.tarefa())

    def test_esc(self):
        self.relogio("Interrupt", None, source="user", reason="stop")
        self.conferir_parado()

    def test_outro_agente_comeca(self):
        self.relogio("SubagentStart", "revisor", agent_id="r1")
        self.conferir_parado()
        self.assertEqual(self.agente("revisor")["desde"], self.agora)

    def test_vez_da_pessoa(self):
        self.aplicar("aguardar", "aprovar")
        self.conferir_parado()

    def test_agente_de_fora_da_fabrica_nao_para_ninguem(self):
        antes = json.dumps(self.e)
        self.relogio("SubagentStart", "Explore", agent_id="x")
        self.relogio("PreToolUse", "Explore", agent_id="x")
        self.relogio("PreToolUse", None)  # o próprio coordenador
        self.assertEqual(json.dumps(self.e), antes)

    def test_quem_segue_rodando_volta_a_contar_sem_perder_nada(self):
        self.relogio("Interrupt", None)
        self.relogio("PreToolUse", agent_id="a1")
        self.assertNotIn("interrompido", self.agente())
        self.assertNotIn("parada", self.tarefa())
        self.relogio("SubagentStop", agent_id="a1")
        self.assertEqual(self.agente()["tempo"], 510)

    def test_sinal_de_outra_chamada_nao_retoma(self):
        self.aplicar("interrompido", "construtor")
        self.relogio("PreToolUse", agent_id="velho")
        self.relogio("PostToolUse", agent_id="a1")  # fim de comando cortado
        self.conferir_parado()

    def test_fim_normal_nao_vira_interrompido(self):
        self.relogio("SubagentStop", agent_id="a1")
        self.relogio("Interrupt", None)
        self.relogio("SubagentStart", "revisor")
        self.aplicar("aguardar", "aprovar")
        self.assertNotIn("interrompido", self.agente())
        self.assertEqual(self.agente()["tempo"], 510)


class RelogioDaTarefa(Base):
    def setUp(self):
        super().setUp()
        self.aplicar("tarefas", "construtor", "A")
        self.relogio("SubagentStart", agent_id="a1")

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
        self.relogio("PostToolUse", agent_id="a1")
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
        self.relogio("SubagentStart", agent_id="a2")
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
        self.assertEqual(self.e, {**estado.vazio("outro pedido"), "conta": True, "planejando": True})
        self.assertEqual(set(self.e["agentes"]), {"planejador", "construtor", "revisor", "seguranca"})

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
        self.e["seguranca"] = {"situacao": "liberado", "commit": COMMIT}

    def test_sem_a_seguranca_liberar_o_commit_nao_entrega(self):
        for seguranca in (None, {"situacao": "bloqueado", "commit": COMMIT},
                          {"situacao": "incompleta", "commit": COMMIT}, {"situacao": "liberado", "commit": "b" * 40}):
            with self.subTest(seguranca=seguranca):
                self.e["seguranca"] = seguranca
                self.assertIn("entrega recusada", self.aplicar("entrega", PR, COMMIT))
                self.assertNotIn("entrega", self.e)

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

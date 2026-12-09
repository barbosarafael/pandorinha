"""Orçamento por pedido: padrão, alteração, pausa e lista de estouros. Nada toca em painel/dados/."""
import sys, tempfile, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "painel"))
import estado, gasto, obra, orcamento, preco

M = "claude-sonnet-5-5"


class Orcamento(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        p = mock.patch.object(estado, "DADOS", Path(pasta.name))
        p.start()
        self.addCleanup(p.stop)

    def test_padrao_de_10_dolares_e_pode_mudar(self):
        self.assertEqual(orcamento.valor(), 10.0)
        orcamento.definir("7,50")
        self.assertEqual(orcamento.valor(), 7.5)

    def test_valor_invalido_e_recusado_e_nao_muda(self):
        for ruim in ("", "abc", "0", "-3", "nan"):
            with self.assertRaises(ValueError):
                orcamento.definir(ruim)
        self.assertEqual(orcamento.valor(), 10.0)

    def test_pausa_so_ao_chegar_no_orcamento(self):
        self.assertFalse(orcamento.estourou(9.99, 10))
        self.assertTrue(orcamento.estourou(10, 10))
        self.assertTrue(orcamento.estourou(12, 10))

    def test_gasto_do_pedido_vem_do_registro(self):
        antes = orcamento.gasto_do_pedido("p1")
        self.assertEqual(antes, 0.0)
        acionamento = {"acionamento": "a", "pedido": "p1", "titulo": "x", "agente": "construtor"}
        gasto.anotar(acionamento)
        gasto.anotar({**acionamento, "fim": 2.0, "completo": True, "total": {M: {"entrada": 0, "saida": 1_000_000,
                      "cache_escrita": 0, "cache_leitura": 0}}, "tarefas": [], "passos": [], "passos_incompletos": False,
                      "sessoes": []})
        self.assertAlmostEqual(orcamento.gasto_do_pedido("p1"), 10.0)

    def test_medidor_soma_o_custo_ao_vivo(self):
        m = gasto.Medidor("p2", "x", "construtor")
        m.ler({"type": "assistant", "message": {"id": "m1", "model": M, "content": [],
                                                "usage": {"input_tokens": 1_000_000, "output_tokens": 0}}})
        self.assertAlmostEqual(m.custo_agora(), preco.TABELA[M][0])

    def test_estouros_aparecem_com_quanto_passou_e_um_por_pedido(self):
        orcamento.anotar_estouro("r1", "Botão Remover", 10.4, 10)
        orcamento.anotar_estouro("r1", "Botão Remover", 20.5, 20)
        orcamento.anotar_estouro("r2", "Outro", 11, 10)
        v = orcamento.visao()
        self.assertEqual([e["titulo"] for e in v["estouros"]], ["Outro", "Botão Remover"])
        self.assertAlmostEqual(v["estouros"][1]["passou"], 0.5)
        self.assertEqual(v["valor"], 10.0)

    def test_pedido_novo_fixa_o_orcamento_e_mudar_nao_afeta_o_em_andamento(self):
        orcamento.definir("5")
        o = obra.nova({**obra.NOVOS, "id": "x"}, {}, None, None)
        self.assertEqual(o["orcamento"], 5.0)
        orcamento.definir("50")
        seguinte = obra.nova({**obra.NOVOS, "id": "y", "orcamento": 5.0, "orcamento_passo": 5.0}, {}, None, None)
        self.assertEqual(seguinte["orcamento"], 5.0)


if __name__ == "__main__":
    unittest.main()

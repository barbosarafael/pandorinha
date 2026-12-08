"""Avanço das entregas. Listas de exemplo; Git e GitHub falsos; nada toca em painel/dados/."""
import copy, unittest

from test_estado import PR, Base, estado
import test_merges

LISTAS = [{"id": "exemplo", "nome": "Exemplo", "entregas": [
    {"numero": n, "nome": f"Parte {n}", "ganha": "g", "pronta": "p"} for n in (1, 2, 3)]}]
OUTRA_LISTA = {"id": "outra", "nome": "Outra", "entregas": copy.deepcopy(LISTAS[0]["entregas"])}


class Avanco(Base):
    # Reaproveita o GitHub falso dos merges sem repetir os testes dele.
    rodar, entregar, proximo = test_merges.Merges.rodar, test_merges.Merges.entregar, test_merges.Merges.proximo

    def setUp(self):
        super().setUp()
        self.github = {}
        self.falso(estado.subprocess, "run", side_effect=self.rodar)
        self.aplicar("novo", "pedido")
        self.e["avanco"] = {}
        self.listas = LISTAS
        self.falso(estado.ideias, "listas", side_effect=lambda: copy.deepcopy(self.listas))
        self.falso(estado.ideias, "desfeitas", return_value=set())

    def marcas(self):
        lista = estado.ideias.marcar(estado.ideias.listas(), self.e.get("avanco", {}))[0]
        return [e["situacao"] for e in lista["entregas"]], lista["concluida"]

    def comecar(self):
        self.aplicar("proxima")
        self.aplicar("comecar-entrega")

    INICIAL = (["proxima", "pendente", "pendente"], False)
    ANDAMENTO = (["andamento", "proxima", "pendente"], False)

    def test_so_o_ok_marca_em_andamento(self):
        self.assertIn("entrega 1: Parte 1", self.aplicar("proxima"))
        self.assertEqual(self.marcas(), self.INICIAL)
        self.aplicar("comecar-entrega")
        self.assertEqual(self.marcas(), self.ANDAMENTO)

    def test_cancelar_antes_ou_depois_do_ok(self):
        self.aplicar("proxima")
        self.aplicar("cancelar-entrega")
        self.aplicar("comecar-entrega")
        self.assertEqual(self.marcas(), self.INICIAL)
        self.comecar()
        self.aplicar("cancelar-entrega")
        self.assertEqual(self.marcas(), self.INICIAL)

    def test_so_o_merge_confirmado_faz(self):
        self.comecar()
        self.entregar()
        self.assertEqual(self.marcas(), self.ANDAMENTO)
        self.proximo()  # sem confirmação
        self.github[PR] = ("OPEN", "")
        self.proximo()
        self.assertEqual(self.marcas(), self.ANDAMENTO)
        self.assertIn("aguarda o merge", self.aplicar("proxima"))
        self.assertNotIn("alvo", self.e)
        self.github[PR] = ("MERGED", "2026-01-01T00:00:00Z")
        self.assertEqual(self.marcas(), self.ANDAMENTO)  # só no pedido seguinte
        self.proximo()
        self.assertEqual(self.marcas(), (["feita", "proxima", "pendente"], False))
        self.assertIn("entrega 2", self.aplicar("proxima"))

    def datas(self):
        lista = estado.ideias.marcar(estado.ideias.listas(), self.e["avanco"])[0]
        return [e.get("data") for e in lista["entregas"]]

    def test_merge_confirmado_ja_traz_a_data(self):
        self.comecar()
        self.entregar()
        self.assertEqual(self.datas(), [None, None, None])
        self.github[PR] = ("MERGED", "2026-01-15T12:00:00Z")
        self.proximo()
        self.assertEqual(self.datas(), ["15/01/2026", None, None])

    def test_feita_antiga_busca_ate_conseguir_e_nao_perde(self):
        self.e["avanco"] = {"exemplo": {"1": {"situacao": "feita", "pr": PR}}}
        for resposta in (None, ("OPEN", ""), ("MERGED", ""), ("MERGED", "ilegível")):
            if resposta:
                self.github[PR] = resposta
            self.proximo()
            self.assertEqual(self.datas(), ["", None, None])
            self.assertEqual(self.marcas()[0][0], "feita")
        self.github[PR] = ("MERGED", "2026-01-15T12:00:00Z")
        self.proximo()
        self.assertEqual(self.datas()[0], "15/01/2026")
        del self.github[PR]
        self.proximo()
        self.assertEqual(self.datas()[0], "15/01/2026")

    def test_pr_fechada_sem_merge_desfaz(self):
        self.comecar()
        self.entregar()
        self.github[PR] = ("CLOSED", "")
        self.proximo()
        self.assertEqual(self.marcas(), self.INICIAL)

    def test_outro_pedido_nao_mexe_no_andamento(self):
        self.comecar()
        self.proximo()
        self.entregar()  # PR de outro assunto
        self.assertEqual(self.e["avanco"]["exemplo"]["1"], {"situacao": "andamento", "pr": ""})
        self.assertIn("sem PR", self.aplicar("proxima"))
        self.aplicar("cancelar-entrega")
        self.assertEqual(self.marcas(), self.INICIAL)

    def test_lista_toda_feita_e_concluida(self):
        self.e["avanco"] = {"exemplo": {str(n): {"situacao": "feita", "pr": PR} for n in (1, 2, 3)}}
        self.assertEqual(self.marcas(), (["feita"] * 3, True))
        self.assertIn("não há entrega pendente", self.aplicar("proxima"))

    def comandos(self):
        listas = estado.ideias.marcar(estado.ideias.listas(), self.e["avanco"])
        return [e["comando"] for lista in listas for e in lista["entregas"] if "comando" in e]

    def test_comando_so_na_proxima_de_cada_lista_liberada(self):
        self.listas = LISTAS + [OUTRA_LISTA]
        pedido = "/build próxima entrega da lista "
        self.assertEqual(self.comandos(), [pedido + "exemplo", pedido + "outra"])
        self.e["avanco"] = {"exemplo": {str(n): {"situacao": "feita", "pr": PR} for n in (1, 2, 3)}}
        self.assertEqual(self.comandos(), [pedido + "outra"])

    def test_entrega_em_andamento_tira_todos_os_comandos(self):
        self.listas = LISTAS + [OUTRA_LISTA]
        self.aplicar("proxima", "outra")
        self.aplicar("comecar-entrega")
        self.assertEqual(self.comandos(), [])

    def test_duas_listas_pergunta_qual(self):
        self.listas = LISTAS + [OUTRA_LISTA]
        self.assertIn("Qual lista? exemplo, outra", self.aplicar("proxima"))
        self.assertNotIn("alvo", self.e)
        self.aplicar("proxima", "outra")
        self.assertEqual(self.e["alvo"], {"lista": "outra", "numero": 1})


class Semente(unittest.TestCase):
    def test_entrega_1_feita_e_a_2_em_andamento_neste_pedido(self):
        e = estado.semear(estado.vazio("Avanço: entrega 2 de entregas/acompanhar-ideias.md"))
        lista = e["avanco"]["acompanhar-ideias"]
        self.assertEqual((lista["1"]["situacao"], lista["1"]["pr"][-3:]), ("feita", "/20"))
        self.assertEqual(lista["2"], {"situacao": "andamento", "pr": ""})
        estado.anotar_pr_da_entrega(e, PR)
        self.assertEqual(lista["2"], {"situacao": "andamento", "pr": PR})

    def test_uma_unica_vez_e_sem_inventar_a_2(self):
        e = estado.semear(estado.vazio("outro pedido"))
        self.assertEqual(list(e["avanco"]["acompanhar-ideias"]), ["1"])
        e["avanco"] = {}
        self.assertEqual(estado.semear(e)["avanco"], {})


if __name__ == "__main__":
    unittest.main()

"""Começar várias tarefas em fila. Claude e gh são falsos."""
import json, sys, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
sys.path.insert(0, str(RAIZ / "testes"))
import ciclo, estado, fila, obra, pedido, servidor
import test_obra

MARCOS = "## M4. Usar\n\n- [ ] A\n- [ ] B\n\n## Ideias\n\n- [ ] C\n"
TRES = [{"marco": "Ideias", "nome": "C"}, {"marco": "M4. Usar", "nome": "B"}, {"marco": "M4. Usar", "nome": "A"}]


class Fila(test_obra.Projeto):
    def setUp(self):
        super().setUp()
        (self.repo / "marcos.md").write_text(MARCOS)
        self.git("commit", "-am", "marcos")
        self.git("push", "origin", "main")
        (self.pasta / "plano").write_text("PLANO completo")
        self.falso(pedido, "atual", new=None)

    def comecar(self):
        fila.comecar(TRES, servidor.conferir_terminal_livre)
        self.planejado()

    def planejado(self):
        self.esperar(lambda: pedido.situacao()["situacao"] != "planejando")

    def marcas(self):
        return [x["marca"] for x in fila.visao()["itens"]]

    def entrou(self, nome="A", tipo=""):
        """O que ciclo.ao_ligar devolve depois do merge, com o painel já livre."""
        pedido.atual = None
        pedido.guardar_aberto()
        return {"item": nome, "tipo": tipo, "pr": test_obra.PR}

    def ligar(self, entrou, sozinho=True):
        fila.ao_ligar(entrou, sozinho, servidor.conferir_terminal_livre)

    def test_segue_a_ordem_do_backlog_e_pede_so_o_plano_da_primeira(self):
        self.comecar()
        v = fila.visao()
        self.assertEqual([x["nome"] for x in v["itens"]], ["A", "B", "C"])
        self.assertEqual(self.marcas(), ["Em andamento", "Próxima: começa após seu merge", "Na fila"])
        self.assertEqual((v["pausa"], pedido.situacao()["item"]), ("", "A"))
        self.assertEqual(len(self.linhas("planejamentos")), 1)
        self.assertEqual(self.chamadas(), [])  # nada é construído sem o ok
        with self.assertRaises(fila.Recusado):
            self.comecar()

    def test_a_segunda_so_comeca_depois_do_merge_da_primeira(self):
        self.comecar()
        self.ligar(self.entrou())
        self.planejado()
        self.assertEqual(pedido.situacao()["item"], "B")
        self.assertEqual(self.marcas()[:2], ["Feita", "Em andamento"])

    def test_religado_pela_pessoa_volta_pausada_sem_repetir(self):
        self.comecar()
        self.ligar(None, sozinho=False)
        self.assertEqual(fila.visao()["pausa"], fila.RELIGADA)
        fila.continuar(fila.visao()["passo"], servidor.conferir_terminal_livre)
        self.assertEqual((fila.visao()["pausa"], len(self.linhas("planejamentos"))), ("", 1))

    def test_merge_com_a_fila_pausada_avanca_mas_nao_pede(self):
        self.comecar()
        self.ligar(None, sozinho=False)
        self.ligar(self.entrou())
        self.assertEqual((fila.visao()["posicao"], pedido.situacao()["situacao"]), (2, "livre"))

    def test_descartar_pausa_e_pular_pede_a_seguinte(self):
        self.comecar()
        demanda = fila.da_fila()
        pedido.descartar(demanda[1]["id"])
        fila.saiu(demanda)
        self.assertEqual(fila.visao()["pausa"], "Você descartou a tarefa.")
        fila.pular(fila.visao()["passo"], servidor.conferir_terminal_livre)
        self.planejado()
        self.assertEqual(pedido.situacao()["item"], "B")
        self.assertEqual(self.marcas()[:2], ["Pulada", "Em andamento"])

    def test_falha_na_construcao_pausa_e_continuar_pede_o_plano_de_novo(self):
        self.comecar()
        self.modo("falha")
        pedido.aprovar(pedido.situacao()["id"])
        obra.construir(pedido.situacao()["id"])
        self.ate_o_fim()
        self.assertEqual(fila.visao()["pausa"], "A construção falhou.")
        fila.continuar(fila.visao()["passo"], servidor.conferir_terminal_livre)
        self.planejado()
        self.assertEqual((pedido.situacao()["item"], fila.visao()["pausa"], obra.situacao()), ("A", "", None))

    def test_pr_fechada_sem_merge_pausa(self):
        self.comecar()
        pedido.aprovar(pedido.situacao()["id"])
        obra.construir(pedido.situacao()["id"])
        s = self.ate_o_fim()
        self.assertEqual((s["situacao"], fila.visao()["pausa"]), ("entregue", ""), s["motivo"])
        self.falso(ciclo, "memo", new={"id": s["id"], "fase": "fechada", "motivo": ""})
        self.assertEqual(fila.visao()["pausa"], "A PR foi fechada sem merge.")

    def test_tarefa_grande_pausa_e_depois_da_lista_continua_com_as_demais(self):
        (self.pasta / "plano").write_text("Ideia grande: dividir\n\n1. Uma.")
        self.comecar()
        self.assertEqual(fila.visao()["pausa"], fila.LISTA)
        with self.assertRaises(fila.Recusado):
            fila.continuar(fila.visao()["passo"], servidor.conferir_terminal_livre)
        (self.pasta / "plano").write_text("PLANO completo")
        self.ligar(self.entrou(tipo="lista"))
        self.assertEqual((fila.visao()["pausa"], self.marcas()[0]), (fila.LISTA_GUARDADA, "Virou lista"))
        fila.continuar(fila.visao()["passo"], servidor.conferir_terminal_livre)
        self.planejado()
        self.assertEqual(pedido.situacao()["item"], "B")

    def test_cancelar_mantem_o_backlog_e_o_que_esta_no_painel(self):
        self.comecar()
        fila.encerrar(fila.visao()["id"])
        self.assertIsNone(fila.visao())
        self.assertEqual(pedido.situacao()["item"], "A")
        self.assertEqual((self.repo / "marcos.md").read_text(), MARCOS)
        self.ligar(self.entrou())  # o merge da que estava em andamento não puxa outra
        self.assertEqual((pedido.situacao()["situacao"], len(self.linhas("planejamentos"))), ("livre", 1))

    def test_tirar_uma_esperando_mantem_as_outras_e_nunca_a_planeja(self):
        self.comecar()
        fila.tirar(fila.visao()["id"], "B")
        v = fila.visao()
        self.assertEqual(([x["nome"] for x in v["itens"]], v["posicao"], v["total"]), (["A", "C"], 1, 2))
        self.assertEqual((self.repo / "marcos.md").read_text(), MARCOS)
        self.ligar(self.entrou())
        self.planejado()
        self.assertEqual((pedido.situacao()["item"], len(self.linhas("planejamentos"))), ("C", 2))

    def test_tirar_com_a_fila_pausada_nao_comeca_nada(self):
        self.comecar()
        self.ligar(None, sozinho=False)
        fila.tirar(fila.visao()["id"], "C")
        self.assertEqual((fila.visao()["pausa"], self.marcas()), (fila.RELIGADA, ["Pausada", "Na fila"]))
        self.assertEqual(len(self.linhas("planejamentos")), 1)

    def test_a_da_vez_a_ja_feita_e_a_tela_antiga_nao_saem_por_tirar(self):
        self.comecar()
        ident = fila.visao()["id"]
        self.ligar(self.entrou())
        self.planejado()
        for args in ((ident, "A"), (ident, "B"), (ident, "outra"), ("antiga", "C")):
            with self.assertRaises(fila.Recusado):
                fila.tirar(*args)
        self.assertEqual([x["nome"] for x in fila.visao()["itens"]], ["A", "B", "C"])

    def test_a_ultima_conclui_a_fila(self):
        fila.comecar([TRES[0]], servidor.conferir_terminal_livre)
        self.planejado()
        self.ligar(self.entrou("C"))
        self.assertIsNone(fila.visao())

    def test_as_rotas_exigem_senha(self):
        for rota in ("/fila", "/fila-continuar", "/fila-pular", "/fila-tirar", "/fila-encerrar"):
            self.assertIn(rota, servidor.COM_SENHA)


if __name__ == "__main__":
    unittest.main()

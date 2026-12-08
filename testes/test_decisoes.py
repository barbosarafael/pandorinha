"""Ideia grande, fora do marco e próxima entrega, só pelo painel. Claude e gh são falsos e o
projeto é uma cópia temporária (a mesma de test_obra)."""
import json, sys, threading, unittest
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "painel"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import estado, obra, pedido, servidor
import test_obra, test_pedido

LISTA = ("**Ideia grande:** muita coisa.\n1. Um. **Você ganha:** a. **Pronta quando:** b.\n"
         "2. Dois. **Você ganha:** c. **Pronta quando:** d.")
FORA = "**Fora do marco atual:** não ajuda o marco.\n**Problema:** x"
PR = test_obra.PR


class Decisoes(test_obra.Projeto):
    def setUp(self):
        super().setUp()
        self.falso(pedido, "atual", new=None)
        self.addCleanup(pedido.encerrar)
        e = estado.vazio()
        e["placar"]["seguidos"] = 3
        estado.ARQUIVO.write_text(json.dumps(e))

    def planejar(self, texto, com_senha=False):
        (self.pasta / "plano").write_text(texto)
        pedido.pedir("quero muita coisa", com_senha)
        self.esperar(lambda: pedido.atual is None or pedido.situacao()["situacao"] != "planejando"
                     and not pedido.situacao()["preparando"])
        return pedido.situacao()

    def branches(self):
        return self.git("branch", "--list", "pandorinha/*")

    def placar_intacto(self):
        self.assertEqual((self.estado()["placar"]["seguidos"], self.estado()["placar"]["pendentes"]), (3, []))

    def test_aprovar_lista_guarda_identica_revisa_e_abre_pr(self):
        s = self.planejar(LISTA)
        self.assertEqual((s["tipo"], self.branches(), self.chamadas()), ("lista", "", []))
        with self.assertRaisesRegex(pedido.Recusado, "Aprovar lista"):
            pedido.aprovar(s["id"])
        obra.guardar_texto(s["id"], "lista")
        o = self.ate_o_fim()
        self.assertEqual((o["situacao"], o["pr"], o["fabrica"]), ("entregue", PR, []), o["motivo"])
        self.assertEqual(self.git("show", f"{o['branch']}:entregas/nova.md"), LISTA)
        self.assertEqual(self.git("diff", "--name-status", f"main...{o['branch']}"), "A\tentregas/nova.md")
        self.assertEqual([c["papel"] for c in self.chamadas()], ["construtor", "revisor", "seguranca"])
        e = self.estado()
        self.assertEqual((e["aguardando"], e.get("entrega"), e["avanco"].get("nova")),
                         ("fazer o merge da PR da lista", None, None))
        self.assertIsNone(pedido.do_terminal())
        self.placar_intacto()
        self.assertFalse([x for x in self.linhas("gh") if '"merge"' in x])
        obra.encerrar(o["id"])
        self.assertEqual((obra.situacao(), self.estado()["aguardando"]), (None, ""))

    def test_cancelar_lista_nao_cria_nada(self):
        s = self.planejar(LISTA, com_senha=True)
        pedido.descartar(s["id"])
        self.assertEqual((pedido.situacao()["situacao"], obra.situacao(), self.branches(), self.prs()),
                         ("livre", None, "", []))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_ajustar_e_fazer_de_uma_vez(self):
        s = self.planejar(LISTA)
        (self.pasta / "plano").write_text("PLANO de uma vez")
        pedido.ajustar(s["id"], "Fazer de uma vez")
        self.esperar(lambda: pedido.situacao()["situacao"] == "pronto")
        s = pedido.situacao()
        self.assertEqual((s["tipo"], s["bloqueio"]), ("plano", ""))
        pedido.aprovar(s["id"])

    def test_reprovacao_ao_guardar_mostra_motivo_e_branch_sem_pr(self):
        for modo, trecho in (("reprova", "nao confere"), ("altera", "idêntica"), ("extra", "só um arquivo")):
            with self.subTest(modo=modo):
                self.modo(modo)
                obra.guardar_texto(self.planejar(LISTA)["id"], "lista")
                o = self.ate_o_fim()
                self.assertEqual(o["situacao"], "reprovado", o["motivo"])
                self.assertIn(trecho, o["motivo"])
                self.assertTrue(self.git("branch", "--list", o["branch"]))
                self.assertEqual((self.prs(), self.enviadas()), ([], ""))
                with self.assertRaises(pedido.Recusado):
                    obra.tentar(o["id"])
                self.placar_intacto()
                obra.encerrar(o["id"])

    def test_falha_ao_guardar_permite_tentar_de_novo(self):
        self.modo("falha")
        obra.guardar_texto(self.planejar(LISTA)["id"], "lista")
        o = self.ate_o_fim()
        self.assertEqual(o["situacao"], "falhou", o["motivo"])
        self.modo("ok")
        obra.tentar(o["id"])
        o = self.ate_o_fim()
        self.assertEqual((o["situacao"], o["tipo"], len(self.prs())), ("entregue", "lista", 1), o["motivo"])
        self.placar_intacto()

    def fora(self, texto=FORA):
        (self.pasta / "plano").write_text(texto)
        pedido.pedir("quero muita coisa", True)
        self.esperar(lambda: obra.situacao())  # começa sozinho
        return self.ate_o_fim()

    def test_fora_do_marco_guarda_sozinho_e_so_mesmo_assim_libera(self):
        o = self.fora()
        self.assertEqual((o["situacao"], o["tipo"], o["fora"]), ("entregue", "depois", "não ajuda o marco."),
                         o["motivo"])
        self.assertEqual(self.linhas("respostas"), ["allow"])
        self.assertEqual(self.git("diff", "--name-only", f"main...{o['branch']}"), "marcos.md")
        self.assertIsNone(pedido.do_terminal())
        self.assertIsNone(pedido.aprovado())
        with self.assertRaises(pedido.Recusado):
            obra.construir(o["id"])
        self.placar_intacto()
        obra.mesmo_assim(o["id"])
        s = pedido.situacao()
        self.assertEqual((obra.situacao(), s["tipo"], s["texto"], len(self.chamadas())), (None, "plano", FORA, 3))
        pedido.aprovar(s["id"])
        obra.construir(s["id"])
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")

    def test_fora_do_marco_e_grande_decide_a_lista_so_depois(self):
        texto = "**Fora do marco atual:** não ajuda.\n" + LISTA
        o = self.fora(texto)
        self.assertEqual(o["tipo"], "depois")
        with self.assertRaises(pedido.Recusado):
            obra.guardar_texto(o["id"], "lista")
        obra.mesmo_assim(o["id"])
        self.assertEqual(pedido.situacao()["tipo"], "lista")

    def test_fora_do_marco_sem_senha_nao_comeca(self):
        s = self.planejar(FORA)
        self.assertEqual((s["tipo"], obra.situacao(), self.chamadas(), self.branches()), ("fora", None, [], ""))
        with self.assertRaisesRegex(pedido.Recusado, "mesmo assim"):
            pedido.aprovar(s["id"])
        with self.assertRaises(pedido.Recusado):
            obra.guardar_texto(s["id"], "lista")

    def test_fora_do_marco_que_nao_pode_comecar_diz_por_que(self):
        (self.repo / "solto.txt").write_text("x")
        s = self.planejar(FORA, com_senha=True)
        self.esperar(lambda: pedido.situacao()["motivo"])
        self.assertIn("não salvas", pedido.situacao()["motivo"])
        self.assertEqual((obra.situacao(), self.chamadas()), (None, []))
        (self.repo / "solto.txt").unlink()
        obra.guardar_texto(s["id"], "depois")
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")

    def comecar(self):
        (self.pasta / "plano").write_text("PLANO da entrega")
        obra.comecar("coisas", True)
        self.esperar(lambda: pedido.situacao()["situacao"] == "pronto")
        return pedido.situacao()

    def test_comecar_leva_ao_plano_e_so_construir_marca(self):
        self.falso(estado, "print", new=print, create=True)
        s = self.comecar()
        self.assertEqual((s["entrega"], s["pedido"]), ({"lista": "coisas", "numero": 1},
                                                       "Coisas, entrega 1: Primeira"))
        self.assertIn("Placar M1: 3 de 5", s["aviso"])
        self.assertIn("sem lista", self.linhas("planejamentos")[0])
        self.assertNotIn("coisas", self.estado()["avanco"])
        with self.assertRaisesRegex(pedido.Recusado, "Já há um pedido"):
            obra.comecar("coisas", True)
        pedido.aprovar(s["id"])
        self.modo("demora")
        obra.construir(s["id"])
        self.no_meio()
        self.assertEqual(self.estado()["avanco"]["coisas"]["1"]["situacao"], "andamento")
        obra.cancelar(obra.situacao()["id"])
        obra.atual["thread"].join(10)
        self.assertEqual(self.estado()["avanco"]["coisas"], {})

    def test_comecar_confere_os_merges_e_recusa_com_motivo(self):
        e = self.estado()
        e["avanco"] = {"coisas": {"1": {"situacao": "andamento", "pr": PR}}}
        estado.ARQUIVO.write_text(json.dumps(e))
        with self.assertRaisesRegex(pedido.Recusado, "uma entrega por vez"):
            obra.comecar("coisas", True)
        self.falso(estado, "merge_da_pr", return_value=("MERGED", "2026-01-01T00:00:00Z"))
        self.assertEqual(self.comecar()["entrega"], {"lista": "coisas", "numero": 2})
        self.assertEqual(self.estado()["avanco"]["coisas"]["1"]["situacao"], "feita")
        pedido.encerrar()
        with self.assertRaisesRegex(pedido.Recusado, "não há entrega pendente"):
            obra.comecar("outra", True)
        (self.repo / "solto.txt").write_text("x")
        with self.assertRaisesRegex(pedido.Recusado, "não salvas"):
            obra.comecar("coisas", True)


class Senha(test_pedido.SoOPainel):
    def test_novas_acoes_exigem_senha(self):
        guardar = self.falso(obra, "guardar_texto")
        mesmo, comecar = self.falso(obra, "mesmo_assim"), self.falso(obra, "comecar")
        caminhos = ("/guardar-lista", "/guardar-depois", "/mesmo-assim", "/comecar")
        for caminho in caminhos:
            self.assertEqual(self.chamar("POST", caminho, '{"id": "a"}', **self.certos())[0], 403)
        for falso in (guardar, mesmo, comecar):
            falso.assert_not_called()
        for caminho in caminhos:
            self.chamar("POST", caminho, '{"id": "a", "lista": "x"}', **self.certos(), **{"X-Senha": servidor.SENHA})
        self.assertEqual([c.args for c in guardar.call_args_list], [("a", "lista"), ("a", "depois")])
        mesmo.assert_called_once_with("a")
        comecar.assert_called_once_with("x", True)


class Backlog(test_pedido.SoOPainel):
    def comecar(self, nome="Item do backlog", caminho="/comecar-item"):
        return self.chamar("POST", caminho, json.dumps({"nome": nome, "lista": "x"}), **self.certos(),
                           **{"X-Senha": servidor.SENHA})

    def test_comecar_item_so_pede_o_plano(self):
        self.falso(servidor.ideias, "backlog", return_value=[{"marco": "M4", "nome": "Item do backlog"}])
        self.falso(servidor.ciclo, "esquecer")
        pedir = self.falso(pedido, "pedir")
        self.assertEqual(self.chamar("POST", "/comecar-item", '{"nome": "Item do backlog"}', **self.certos())[0], 403)
        self.assertEqual(self.comecar("outro")[0], 409)
        pedir.assert_not_called()
        self.assertEqual(self.comecar()[0], 200)
        pedir.assert_called_once_with("Item do backlog", True, item="Item do backlog")

    def test_ocupado_pelo_terminal_recusa_todo_comecar_ate_liberar(self):
        self.falso(servidor.ideias, "backlog", return_value=[{"marco": "M4", "nome": "Item do backlog"}])
        self.falso(servidor.ciclo, "esquecer")
        na_branch = self.falso(servidor, "na_branch_do_terminal", return_value=False)
        pedir, lista = self.falso(pedido, "pedir"), self.falso(obra, "comecar")
        rodando = estado.vazio("x")
        rodando["agentes"]["construtor"]["desde"] = 1
        for e, branch in ((rodando, False), ({**estado.vazio("x"), "aguardando": "aprovar o plano no terminal"}, False),
                          (estado.vazio("x"), True)):
            estado.ARQUIVO.write_text(json.dumps(e))
            na_branch.return_value = branch
            for caminho in ("/comecar-item", "/comecar"):
                self.assertEqual(self.comecar(caminho=caminho)[0], 409)
        pedir.assert_not_called()
        lista.assert_not_called()
        na_branch.return_value = False
        self.assertEqual(self.comecar()[0], 200)

    def test_pedido_do_terminal_terminado_comecar_volta(self):
        self.falso(servidor.ideias, "backlog", return_value=[{"marco": "M4", "nome": "Item do backlog"}])
        self.falso(servidor.ciclo, "esquecer")
        na_branch = self.falso(servidor, "na_branch_do_terminal", return_value=False)
        self.falso(pedido, "pedir")
        self.falso(obra, "comecar")
        for vez in (obra.VEZ_DO_MERGE, obra.VEZ_AO_GUARDAR["lista"]):
            estado.ARQUIVO.write_text(json.dumps({**estado.vazio("x"), "aguardando": vez}))
            for caminho in ("/comecar-item", "/comecar"):
                na_branch.return_value = False
                self.assertEqual(self.comecar(caminho=caminho)[0], 200)
                # Ainda na branch do terminal: recusa dizendo o que fazer.
                na_branch.return_value = True
                resposta = self.comecar(caminho=caminho)
                self.assertEqual(resposta[0], 409)
                self.assertIn("git switch main", str(resposta[1:]))


# Só os testes desta classe: os herdados já rodam em test_pedido.
for _nome in [n for n in dir(test_pedido.SoOPainel) if n.startswith("test_")]:
    setattr(Senha, _nome, None)
    setattr(Backlog, _nome, None)


if __name__ == "__main__":
    unittest.main()

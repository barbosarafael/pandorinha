"""O item do Backlog é marcado como feito dentro da própria PR. Claude e gh são falsos."""
import json, sys, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
sys.path.insert(0, str(RAIZ / "testes"))
import obra, pedido
import test_obra

MARCOS = "## M4. Usar\n\n- [ ] Fila de pedidos\n- [ ] Outro\n\n## Ideias\n\n- [ ] antiga\n"


class Marca(test_obra.Projeto):
    def construir(self, item):
        (self.repo / "marcos.md").write_text(MARCOS)
        self.git("commit", "-am", "marcos")
        self.git("push", "origin", "main")
        pedido.arquivo_aprovado().write_text(json.dumps(
            {"id": "p1", "pedido": "Fila de pedidos", "texto": "PLANO completo", "item": item}))
        obra.construir("p1")
        return self.ate_o_fim()

    def marcos(self, s):
        return self.git("show", f"{s['branch']}:marcos.md")

    def test_a_pr_leva_so_o_item_do_pedido_marcado(self):
        s = self.construir("Fila de pedidos")
        self.assertEqual(s["situacao"], "entregue", s["motivo"])
        self.assertIn("- [x] Fila de pedidos\n- [ ] Outro", self.marcos(s))
        self.assertIn("- [ ] Fila de pedidos", self.git("show", "main:marcos.md"))

    def test_pedido_escrito_no_chat_nao_marca(self):
        s = self.construir("")
        self.assertNotIn("[x]", self.marcos(s))

    def test_item_que_sumiu_para_sem_pr(self):
        s = self.construir("Não existe")
        self.assertEqual(s["situacao"], "falhou")
        self.assertIn("Não achei o item", s["motivo"])
        self.assertEqual(self.prs(), [])


class Origem(unittest.TestCase):
    def test_o_item_sobrevive_ate_o_plano_aprovado(self):
        self.assertEqual(pedido.novo_item("x", item="Fila")["item"], "Fila")
        self.assertIn("item", pedido.CAMPOS)


if __name__ == "__main__":
    unittest.main()

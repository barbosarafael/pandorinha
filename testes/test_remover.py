"""Remover uma tarefa do Backlog pelo painel. Claude e gh são falsos."""
import json, sys, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
sys.path.insert(0, str(RAIZ / "testes"))
import estado, ideias, obra, servidor
import test_obra

MARCOS = "## M4. Usar\n\n- [ ] Fila\n- [x] Feita\n\n## Ideias\n\n- [ ] Fila\n- [ ] antiga\n"


class SemItem(unittest.TestCase):
    def test_tira_so_a_linha_da_secao_escolhida(self):
        self.assertEqual(ideias.sem_item(MARCOS, "Ideias", "Fila"),
                         MARCOS.replace("## Ideias\n\n- [ ] Fila\n", "## Ideias\n\n"))

    def test_feita_ou_inexistente_nao_muda(self):
        for nome in ("Feita", "Outra"):
            self.assertEqual(ideias.sem_item(MARCOS, "M4. Usar", nome), MARCOS)

    def test_a_rota_exige_senha(self):
        self.assertIn("/remover-item", servidor.COM_SENHA)


class Remover(test_obra.Projeto):
    def setUp(self):
        super().setUp()
        (self.repo / "marcos.md").write_text(MARCOS)
        self.git("commit", "-am", "marcos")
        self.git("push", "origin", "main")

    def test_a_pr_tira_so_a_tarefa_e_nao_constroi(self):
        obra.remover_item("Ideias", "antiga")
        s = self.ate_o_fim()
        self.assertEqual((s["situacao"], s["tipo"]), ("entregue", "remover"), s["motivo"])
        self.assertEqual(self.git("diff", "--name-only", f"main...{s['branch']}").strip(), "marcos.md")
        self.assertEqual(self.git("show", f"{s['branch']}:marcos.md").strip(),
                         MARCOS.replace("- [ ] antiga\n", "").strip())
        self.assertIn("- [ ] antiga", self.git("show", "main:marcos.md"))
        e = json.loads(estado.ARQUIVO.read_text())
        self.assertEqual((e["aguardando"], e.get("entrega")), (obra.VEZ_AO_GUARDAR["remover"], None))
        self.assertEqual(len(self.prs()), 1)

    def test_tarefa_que_nao_esta_pendente_e_recusada(self):
        for marco, nome in (("M4. Usar", "Feita"), ("Ideias", "sumiu"), (None, None)):
            with self.assertRaises(obra.Recusado):
                obra.remover_item(marco, nome)
        self.assertIsNone(obra.situacao())


if __name__ == "__main__":
    unittest.main()

"""O quadro "Precisa de você": o que a tela separa do plano e o que a lista guardada ignora."""
import json, shutil, subprocess, sys, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
import ideias
from test_formatado import PAGINA

TELA = RAIZ / "painel" / "index.html"
NODE = shutil.which("node")
CORRECAO = "**Correção de algo já entregue:** ao aprovar, você confirma."
PLANO = """- **Problema:** exemplo
- **Precisa de você:**
  1. Vale para listas? **Se aprovar assim:** sim, vale.
  2. Mostra a data?
     **Se aprovar assim:** não mostra."""


@unittest.skipUnless(NODE, "sem node para rodar a tela")
class Quadro(unittest.TestCase):
    def rodar(self, expressao):
        tela = TELA.read_text()
        trecho = tela[tela.index("const MARCADO="):tela.index("function desenharMensagem")]
        codigo = f"{PAGINA}{trecho}process.stdout.write(JSON.stringify({expressao}))"
        return json.loads(subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, check=True).stdout)

    def quadro(self, texto, correcao=False, lista=False):
        return self.rodar(f"(q=>q&&q.textContent)(quadroDePontos({json.dumps(texto)},"
                          f"{json.dumps(correcao)},{json.dumps(lista)}))")

    def separar(self, texto):
        return self.rodar(f"separarPontos({json.dumps(texto)})")

    def test_pontos_saem_do_texto_e_entram_contados(self):
        self.assertEqual(self.separar(PLANO)["resto"], "- **Problema:** exemplo")
        saida = self.quadro(PLANO)
        self.assertIn("PRECISA DE VOCÊ (2)", saida)
        self.assertIn("Mostra a data?Se aprovar assim: não mostra.", saida)

    def test_correcao_entra_no_quadro(self):
        texto = f"{CORRECAO}\n{PLANO}"
        self.assertNotIn("Correção", self.separar(texto)["resto"])
        saida = self.quadro(texto, correcao=True)
        self.assertIn("(3)", saida)
        self.assertIn("é correção", saida)
        self.assertIn("teste da falha", saida)
        self.assertNotIn("placar", saida)

    def test_nada_pendente(self):
        texto = "- **Problema:** exemplo\n- **Precisa de você:** nada"
        self.assertEqual(self.quadro(texto), "Nenhuma dúvida: é só aprovar")
        self.assertEqual(self.quadro(texto, lista=True), "Nenhuma dúvida: é só decidir")
        self.assertEqual(self.separar(texto)["resto"], "- **Problema:** exemplo")

    def test_formato_antigo_ou_estranho_fica_inteiro(self):
        for texto in ("- **Problema:** x\n- **Dúvidas:** supus que sim.",
                      "- **Precisa de você:** talvez algo",
                      "- **Precisa de você:**\n  1. Sem a consequência?",
                      "- **Precisa de você:**\n- Vale? Se aprovar assim: sim."):
            with self.subTest(texto=texto):
                self.assertEqual(self.separar(texto), {"resto": texto, "pontos": None})
                self.assertIsNone(self.quadro(texto))

    def test_correcao_antiga_sem_contagem_nem_texto_cortado(self):
        texto = f"{CORRECAO}\n- **Dúvidas:** x"
        self.assertEqual(self.separar(texto)["resto"], texto)
        saida = self.quadro(texto, correcao=True)
        self.assertNotIn("(1)", saida)
        self.assertIn("é correção", saida)


class ListaGuardada(unittest.TestCase):
    def test_pontos_nao_viram_entregas(self):
        entregas = ("1. Primeira. **Você ganha:** a. **Pronta quando:** b.\n"
                    "2. Segunda. **Você ganha:** c. **Pronta quando:** d.\n")
        pontos = "- **Precisa de você:**\n1. Vale? **Se aprovar assim:** sim.\n2. E isto?\n   Se aprovar assim: não.\n"
        for texto in (entregas + pontos, pontos + "\n" + entregas):
            with self.subTest(texto=texto):
                self.assertEqual(ideias.entregas(texto), ideias.entregas(entregas))


if __name__ == "__main__":
    unittest.main()

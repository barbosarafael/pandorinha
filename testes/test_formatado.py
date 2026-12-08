import json
import shutil
import subprocess
import unittest
from pathlib import Path

TELA = Path(__file__).resolve().parent.parent / "painel" / "index.html"
NODE = shutil.which("node")
# Página de mentira: só o que a formatação usa para montar os elementos.
PAGINA = """
function el(tag,classe,texto){
  const x={tag,filhos:texto?[texto]:[],append(...f){this.filhos.push(...f)},
    get textContent(){return this.filhos.map(f=>typeof f==='string'?f:f.textContent).join('')}};
  return x;
}
const html=x=>typeof x==='string'?x:'<'+x.tag+'>'+x.filhos.map(html).join('')+'</'+x.tag+'>';
"""


@unittest.skipUnless(NODE, "sem node para rodar a formatação da tela")
class Formatado(unittest.TestCase):
    def formatar(self, texto):
        tela = TELA.read_text()
        trecho = tela[tela.index("const MARCADO="):tela.index("function desenharMensagem")]
        codigo = f"{PAGINA}{trecho}process.stdout.write(html(formatado({json.dumps(texto)})))"
        return subprocess.run([NODE, "-e", codigo], capture_output=True, text=True, check=True).stdout

    def test_linha_recuada_continua_o_item(self):
        saida = self.formatar("- **Mudanças:**\n  1. Mostrar o botão\n"
                              "     quando houver **plano** em `obra.py`\n  2. Outra")
        self.assertNotIn("<pre>", saida)
        self.assertNotIn("**", saida)
        self.assertNotIn("`", saida)
        self.assertIn("<br></br>quando houver <strong>plano</strong> em <code>obra.py</code></li><li>Outra", saida)

    def test_desenho_sem_cercas_segue_alinhado(self):
        for desenho in ("    Antes          Depois\n    PLANO          PLANO", "  ┌──────┐\n  │ ok   │\n  └──────┘"):
            for antes in ("Na tela:\n", "- Na tela:\n"):
                with self.subTest(desenho=desenho, antes=antes):
                    self.assertIn(f"<pre>{desenho}</pre>", self.formatar(antes + desenho))


if __name__ == "__main__":
    unittest.main()

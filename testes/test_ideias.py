"""Ideias grandes no painel. Os repositórios são temporários; nada toca no projeto real."""
import json, subprocess, sys, tempfile, threading, unittest, urllib.error, urllib.request
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "painel"))
import ideias, servidor

LISTA = """**Ideia grande:** motivo.
1. Primeira coisa. **Você ganha:** ver algo. **Pronta quando:** algo aparece; sem nada, avisa.
2. Segunda coisa. **Você ganha:** pedir algo. **Pronta quando:** o pedido segue.
Suposições: uma por vez.
"""
ESPERADO = [
    {"numero": 1, "nome": "Primeira coisa", "ganha": "ver algo.", "pronta": "algo aparece; sem nada, avisa."},
    {"numero": 2, "nome": "Segunda coisa", "ganha": "pedir algo.", "pronta": "o pedido segue."}]


class Listas(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        p = mock.patch.object(ideias, "RAIZ", self.raiz)
        p.start()
        self.addCleanup(p.stop)
        self.git("init", "-q")
        self.salvar("leia.txt")
        self.mergear()

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args],
                       cwd=self.raiz, check=True, capture_output=True)

    def salvar(self, arquivo, texto=LISTA):
        caminho = self.raiz / arquivo
        caminho.parent.mkdir(exist_ok=True)
        caminho.write_text(texto, encoding="utf-8")
        self.git("add", arquivo)
        self.git("commit", "-qm", arquivo)

    def mergear(self):
        """Faz de conta que o commit atual chegou à main do GitHub."""
        self.git("update-ref", ideias.MERGEADO, "HEAD")

    def test_sem_nenhuma(self):
        self.assertEqual(ideias.listas(), [])

    def test_todas_aparecem_com_textos_iguais_e_sem_suposicoes(self):
        self.salvar("entregas/outra-ideia.md")
        self.salvar("entregas/acompanhar-ideias.md")
        self.mergear()
        self.assertEqual(ideias.listas(),
                         [{"id": "acompanhar-ideias", "nome": "Acompanhar ideias", "entregas": ESPERADO},
                          {"id": "outra-ideia", "nome": "Outra ideia", "entregas": ESPERADO}])

    def test_sem_merge_nao_aparece(self):
        self.salvar("entregas/so-local.md")  # commit sem merge
        (self.raiz / "entregas" / "solta.md").write_text(LISTA)  # nem salva
        self.assertEqual(ideias.listas(), [])

    def test_mudanca_sem_merge_nao_altera_a_lista(self):
        self.salvar("entregas/a.md")
        self.mergear()
        self.salvar("entregas/a.md", "1. Trocada.\n")
        self.assertEqual(ideias.listas()[0]["entregas"], ESPERADO)

    def test_painel_recebe_as_listas_e_erro_nao_vira_lista_vazia(self):
        http = ThreadingHTTPServer(("127.0.0.1", 0), partial(servidor.Quieto, directory=str(self.raiz)))
        threading.Thread(target=http.serve_forever, daemon=True).start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        url = f"http://127.0.0.1:{http.server_port}/ideias.json"
        self.salvar("entregas/a.md")
        self.mergear()
        p = mock.patch.object(servidor.estado, "ARQUIVO", self.raiz / "estado.json")  # nunca o real
        p.start()
        self.addCleanup(p.stop)
        with urllib.request.urlopen(url) as r:
            recebida = json.load(r)[0]
        self.assertEqual((recebida["nome"], recebida["feitas"], recebida["concluida"]), ("A", 0, False))
        self.assertEqual([e["situacao"] for e in recebida["entregas"]], ["proxima", "pendente"])
        self.git("update-ref", "-d", ideias.MERGEADO)
        with self.assertRaises(urllib.error.HTTPError) as erro:
            urllib.request.urlopen(url)
        self.assertEqual(erro.exception.code, 500)
        erro.exception.close()


class Texto(unittest.TestCase):
    def test_entrega_quebrada_em_linhas(self):
        quebrada = LISTA.replace(" **Você", "\n   **Você").replace(" **Pronta", "\n   **Pronta")
        self.assertEqual(ideias.entregas(quebrada), ESPERADO)

    def test_fora_do_formato_nao_some(self):
        self.assertEqual(ideias.entregas("1. Só o nome.\n")[0]["nome"], "Só o nome")


if __name__ == "__main__":
    unittest.main()

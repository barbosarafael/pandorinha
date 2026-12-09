"""Imagens antes/depois. O Chrome e o Git são falsos; nada toca em painel/dados/."""
import contextlib, io, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
import estado, foto


class Imagens(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.fotos = Path(pasta.name) / "fotos"
        self.fotos.mkdir()
        (self.fotos / "velha.png").write_bytes(b"x")
        self.mudou = b"painel/index.html\n"
        for alvo, nome, opcoes in ((estado, "DADOS", {"new": Path(pasta.name)}),
                                   (foto, "git", {"side_effect": self.git})):
            p = mock.patch.object(alvo, nome, **opcoes)
            p.start()
            self.addCleanup(p.stop)

    def git(self, *args):
        if args[0] != "diff":
            return b"abc\n"
        if "--" in args:  # só o arquivo pedido
            return b"".join(a for a in self.mudou.splitlines(True) if a.strip().decode() == args[-1])
        return self.mudou

    def saida_do_visual(self, mudou):
        self.mudou = mudou
        with mock.patch.object(foto.sys, "argv", ["foto.py"]), \
             mock.patch.object(estado, "gravar") as gravar, \
             mock.patch.object(estado, "commit_atual", return_value="abc"), \
             contextlib.redirect_stdout(io.StringIO()) as saida:
            foto.main()
        gravar.assert_called_once_with("visual", ["nada", "abc", ""])
        return saida.getvalue()

    def test_so_textos_dispensam_antes_e_depois(self):
        # A falha: o Revisor reprovava por faltar um antes e depois que não existe.
        for mudou in (b"marcos.md\n", b"guia.md\n", b"guia.md\nmarcos.md\ntestes/test_x.py\n"):
            with self.subTest(mudou=mudou):
                self.assertIn("Só mudaram textos", self.saida_do_visual(mudou))

    def test_outras_mudancas_seguem_como_antes(self):
        for mudou in (b"", b"testes/test_x.py\n", b"guia.md\npainel/servidor.py\n", b"README.md\n"):
            with self.subTest(mudou=mudou):
                self.assertEqual(self.saida_do_visual(mudou), "Nada muda na tela.\n")

    def test_tela_muda_gera_antes_e_depois(self):
        with mock.patch.object(foto, "fotografar", side_effect=lambda html, d: d.write_bytes(b"png")):
            self.assertEqual(foto.gerar("abc"), ("ok", ""))
        self.assertEqual(sorted(a.name for a in self.fotos.iterdir()), ["antes.png", "depois.png"])

    def test_tela_nao_muda(self):
        self.mudou = b""
        self.assertEqual(foto.gerar("abc"), ("nada", ""))
        self.assertFalse(self.fotos.exists())

    def test_falha_nao_deixa_imagem(self):
        def falhar(html, destino):
            destino.write_bytes(b"png")
            if destino.name == "depois.png":
                raise subprocess.TimeoutExpired("chrome", 60)
        with mock.patch.object(foto, "fotografar", side_effect=falhar):
            situacao, motivo = foto.gerar("abc")
        self.assertEqual(situacao, "falhou")
        self.assertIn("demorou", motivo)
        self.assertFalse(self.fotos.exists())

    def test_texto_do_terminal_na_falha(self):
        with mock.patch.object(foto.sys, "argv", ["foto.py", "falhou", "sem", "Chrome"]), \
             mock.patch.object(estado, "gravar") as gravar, \
             mock.patch.object(estado, "commit_atual", return_value="abc"), \
             contextlib.redirect_stdout(io.StringIO()) as saida:
            foto.main()
        gravar.assert_called_once_with("visual", ["falhou", "abc", "sem Chrome"])
        self.assertEqual(saida.getvalue(), "Sem imagem: sem Chrome. O visual não foi conferido.\n")


class Instrucoes(unittest.TestCase):
    def ler(self, agente):
        return (RAIZ / ".claude" / "agents" / f"{agente}.md").read_text()

    def test_planejador_nao_promete_imagem_para_textos(self):
        self.assertIn('só muda o conteúdo de marcos, Backlog ou guia, escreva "nada muda na tela" e não prometa',
                      self.ler("planejador"))

    def test_revisor_dispensa_so_textos_e_mantem_a_tela_prometida(self):
        texto = self.ler("revisor")
        self.assertIn("mesmo que o plano tenha prometido antes e depois", texto)
        self.assertIn("botões, títulos, avisos ou desenho da tela e ela não está lá é MUDANCAS", texto)


class ForaDoGit(unittest.TestCase):
    def test_imagens_sao_ignoradas(self):
        r = subprocess.run(["git", "check-ignore", "-q", "painel/dados/fotos/antes.png"], cwd=RAIZ)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()

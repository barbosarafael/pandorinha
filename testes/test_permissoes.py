"""O que roda sem pergunta e o que continua pedindo ok."""
import fnmatch, json, subprocess, sys, unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
import rotina

P = json.loads((RAIZ / ".claude" / "settings.json").read_text())["permissions"]


def liberado(comando):
    """Aproxima o casamento das regras Bash do Claude Code, em que * aceita qualquer texto."""
    return any(fnmatch.fnmatchcase(comando, r[5:-1]) for r in P["allow"] if r.startswith("Bash("))


class Permissoes(unittest.TestCase):
    def test_envio_so_pela_rotina(self):
        # Quem envia é a rotina da PR, depois da Segurança: push direto pede ok.
        self.assertEqual([r for r in P["allow"] if "push" in r], [])
        self.assertFalse(liberado("git push -u origin HEAD"))

    def test_nenhuma_edicao_liberada(self):
        self.assertTrue({"Edit(/.claude/**)", "Edit(/CLAUDE.md)"} <= set(P["ask"]))
        self.assertEqual([r for r in P["allow"] if r.startswith(("Edit", "Write"))], [])

    def test_formas_abertas_pedem_ok(self):
        for comando in ("gh pr create --base main --body-file /etc/passwd",
                        "gh pr create --base main --repo outro/x", "gh pr create --base main --head x",
                        "gh pr create --base main --base outra", "git add -f x.png", "git add x.png -f",
                        "git add x.png --force", "git add -A", "git commit --amend",
                        "git commit -m x --no-verify"):
            with self.subTest(comando=comando):
                self.assertFalse(liberado(comando))

    def test_rotina_segue_liberada(self):
        for comando in ('python3 painel/rotina.py salvar "x" a.py', 'python3 painel/rotina.py pr "t" "b"'):
            with self.subTest(comando=comando):
                self.assertTrue(liberado(comando))

    def test_merge_segue_negado(self):
        self.assertIn("Bash(gh pr merge *)", P["deny"])
        self.assertFalse([r for r in P["allow"] if "merge" in r or r in ("Bash", "Bash(*)")])


class Rotina(unittest.TestCase):
    """O Git e o gh são falsos."""

    def setUp(self):
        self.branch, self.preparados = "pandorinha/x\n", "a.py\0"
        self.rodar = self.falso("rodar")
        self.conferir = self.falso("conferir_seguranca")
        self.falso("saida", side_effect=lambda *c: self.branch if "branch" in c else self.preparados)

    def falso(self, nome, **opcoes):
        p = mock.patch.object(rotina, nome, **opcoes)
        self.addCleanup(p.stop)
        return p.start()

    def comandos(self):
        return [c.args for c in self.rodar.call_args_list]

    def test_salvar(self):
        rotina.main(["salvar", "msg", "a.py"])
        self.assertEqual(self.comandos(), [("git", "add", "--", "a.py"), ("git", "commit", "--message=msg")])

    def test_opcoes_sao_recusadas(self):
        for args in (["salvar", "m", "-f", "a"], ["salvar", "m", "a", "--force"], ["salvar", "m", "--amend"],
                     ["salvar", "m", "a", "--no-verify"], ["salvar", "m"], ["pr", "t"],
                     ["pr", "t", "b", "--body-file", "x"], ["pr", "t", "b", "--repo", "x"],
                     ["pr", "t", "b", "--head", "x"], ["pr", "t", "b", "--base", "x"], ["merge", "1"]):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                rotina.main(args)
        self.rodar.assert_not_called()

    def test_texto_com_cara_de_opcao_continua_texto(self):
        rotina.main(["pr", "--repo=x", "--body-file=y"])
        self.assertEqual(self.comandos(),
                         [("git", "push", "-u", "origin", "HEAD"), ("gh", "pr", "create", "--base=main", "--title=--repo=x", "--body=--body-file=y")])

    def test_dados_locais_nao_entram_no_commit(self):
        self.preparados = "painel/dados/fotos/antes.png\0"
        with self.assertRaises(SystemExit):
            rotina.main(["salvar", "m", "a.py"])
        self.assertNotIn("commit", [c[1] for c in self.comandos()])

    def test_fora_da_branch_pandorinha(self):
        self.branch = "main\n"
        for args in (["salvar", "m", "a"], ["pr", "t", "b"]):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                rotina.main(args)
        self.rodar.assert_not_called()


if __name__ == "__main__":
    unittest.main()

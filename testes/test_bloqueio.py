"""Bloqueio de merge. Os comandos abaixo são só texto entregue ao bloqueio: nenhum é executado."""
import contextlib, io, json, sys, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / ".claude" / "hooks"))
import bloquear_merge

TRABALHO = "pandorinha/exemplo"

# Barrados em qualquer branch.
BARRADOS = (
    "gh pr merge",
    "gh pr merge 7 --squash",
    "gh -R dono/repo pr merge 7",
    "cd /x && gh pr merge 7",
    "echo ok; gh pr merge 7",
    "echo $(gh pr merge 7)",
    "gh pr \\\nmerge 7",
    "gh api -X PUT repos/dono/repo/pulls/7/merge",
    "gh api repos/dono/repo/git/refs/heads/main -f sha=abc",
    "git push origin main",
    "git push origin master",
    "git push -u origin main",
    "git push origin HEAD:main",
    "git push origin trabalho:refs/heads/main",
    "git push origin +trabalho",
    "git -C /x push origin main",
    "git push -f origin trabalho",
    "git push --force origin trabalho",
    "git push --force-with-lease",
    "git push --all",
    "git push --mirror origin",
    "git switch main && git push",
    "git checkout main; git push origin HEAD",
    "bash <<'FIM'\ngh pr merge 7\nFIM",
    "cat <<'FIM'\ntexto\nFIM\ngit push origin main",
)

# Liberados numa branch de trabalho.
LIBERADOS = (
    "git push",
    "git push -u origin HEAD",
    "git push origin pandorinha/exemplo",
    "gh pr create --base main --title t --body b",
    "gh pr view 7",
    "gh api repos/dono/repo/pulls/7",
    "git merge main",
    "git switch main && git pull",
    "git log main",
    "python3 painel/estado.py resultado construtor <<'FIM'\ngh pr merge fica com a pessoa\nFIM",
)

# Dependem da branch: barrados quando se está na main.
SEM_DESTINO = ("git push", "git push origin", "git push -u origin HEAD")


class Bloqueio(unittest.TestCase):
    def codigo(self, entrada, branch=TRABALHO):
        """Código de saída do bloqueio: 0 libera, 2 barra."""
        texto = entrada if isinstance(entrada, str) else json.dumps(entrada)
        with mock.patch.object(bloquear_merge, "branch_atual", return_value=branch), \
                mock.patch.object(bloquear_merge.sys, "stdin", io.StringIO(texto)), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                bloquear_merge.main()
            except SystemExit as saida:
                return saida.code
        return 0

    def bash(self, comando, branch=TRABALHO):
        return self.codigo({"tool_name": "Bash", "tool_input": {"command": comando}}, branch)

    def test_barrados(self):
        for comando in BARRADOS:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 2)

    def test_liberados(self):
        for comando in LIBERADOS:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 0)

    def test_push_sem_destino_estando_na_main(self):
        for branch in ("main", "master"):
            for comando in SEM_DESTINO:
                with self.subTest(branch=branch, comando=comando):
                    self.assertEqual(self.bash(comando, branch), 2)

    def test_conectores(self):
        self.assertEqual(self.codigo({"tool_name": "mcp__github__merge_pull_request"}), 2)
        self.assertEqual(self.codigo({"tool_name": "mcp__github__get_pull_request"}), 0)

    def test_outra_ferramenta_e_liberada(self):
        self.assertEqual(self.codigo({"tool_name": "Read", "tool_input": {}}), 0)

    def test_entrada_ilegivel_e_barrada(self):
        self.assertEqual(self.codigo("isto não é json"), 2)


if __name__ == "__main__":
    unittest.main()

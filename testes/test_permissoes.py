"""O que roda sem pergunta e o que continua pedindo ok."""
import json, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
P = json.loads((RAIZ / ".claude" / "settings.json").read_text())["permissions"]


class Permissoes(unittest.TestCase):
    def test_envio_so_da_branch_atual(self):
        self.assertEqual([r for r in P["allow"] if "push" in r], ["Bash(git push -u origin HEAD)"])

    def test_regras_da_fabrica_pedem_ok(self):
        self.assertTrue({"Edit(/.claude/**)", "Edit(/CLAUDE.md)"} <= set(P["ask"]))
        self.assertEqual([r for r in P["allow"] if r.startswith(("Edit", "Write"))], ["Edit(/painel/index.html)"])

    def test_merge_segue_negado(self):
        self.assertIn("Bash(gh pr merge *)", P["deny"])
        self.assertFalse([r for r in P["allow"] if "merge" in r or r in ("Bash", "Bash(*)")])


if __name__ == "__main__":
    unittest.main()

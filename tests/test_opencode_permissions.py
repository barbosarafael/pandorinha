import json
import unittest
from pathlib import Path


class OpenCodePermissionsTest(unittest.TestCase):
    def test_planner_and_code_reviewer_cannot_edit(self):
        config = json.loads(Path("opencode.json").read_text())
        for agent in ("planner", "code-reviewer"):
            with self.subTest(agent=agent):
                edit_rules = [
                    rule
                    for rule in config["agents"][agent]["permissions"]
                    if rule["action"] == "edit"
                ]
                self.assertEqual(
                    edit_rules, [{"action": "edit", "resource": "*", "effect": "deny"}]
                )

    def test_unittest_is_allowed_but_shell_and_external_access_require_approval(self):
        config = json.loads(Path("opencode.json").read_text())
        rules = config["permissions"]
        self.assertIn(
            {"action": "shell", "resource": "*", "effect": "ask"}, rules
        )
        self.assertIn(
            {
                "action": "shell",
                "resource": "python3 -m unittest discover -s tests -v",
                "effect": "allow",
            },
            rules,
        )
        self.assertIn(
            {"action": "external_directory", "resource": "*", "effect": "ask"},
            rules,
        )
        self.assertNotIn("permissions", config["agents"]["tdd-guide"])


if __name__ == "__main__":
    unittest.main()

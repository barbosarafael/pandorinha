import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class ContainerConfigurationTest(unittest.TestCase):
    def test_container_uses_fixed_official_image_and_git(self):
        dockerfile = (ROOT / "docker" / "Dockerfile").read_text()
        self.assertIn("ghcr.io/anomalyco/opencode:2.4.3@sha256:", dockerfile)
        self.assertIn("git", dockerfile)

    def test_only_container_policy_grants_routine_operations(self):
        config = json.loads((ROOT / "docker" / "opencode.json").read_text())
        self.assertIn(
            {"action": "shell", "resource": "*", "effect": "allow"},
            config["permissions"],
        )
        for agent in ("planner", "architect", "tdd-guide", "code-reviewer"):
            self.assertIn(
                {"action": "shell", "resource": "*", "effect": "allow"},
                config["agents"][agent]["permissions"],
            )
        self.assertIn(
            {"action": "edit", "resource": "*", "effect": "allow"},
            config["agents"]["tdd-guide"]["permissions"],
        )


if __name__ == "__main__":
    unittest.main()

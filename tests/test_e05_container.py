import json
import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class ContainerConfigurationTest(unittest.TestCase):
    def test_node_22_and_npm_are_copied_from_pinned_official_image(self):
        dockerfile = (ROOT / "docker" / "Dockerfile").read_text()
        self.assertRegex(dockerfile, r"FROM node:22-alpine3\.24@sha256:[0-9a-f]{64} AS node")
        self.assertIn("COPY --from=node /usr/local/bin/node /usr/local/bin/node", dockerfile)
        self.assertIn("COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm", dockerfile)
        self.assertIn("npm-cli.js", dockerfile)

    def test_container_uses_fixed_official_image_and_git(self):
        dockerfile = (ROOT / "docker" / "Dockerfile").read_text()
        self.assertIn("ghcr.io/anomalyco/opencode:2.4.4@sha256:", dockerfile)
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

    def test_external_directories_denied_except_container_tmp(self):
        # /tmp é tmpfs do próprio contêiner; a regra mais específica vem depois do deny geral.
        rules = [p for p in json.loads((ROOT / "docker" / "opencode.json").read_text())["permissions"]
                 if p["action"] == "external_directory"]
        self.assertEqual(rules, [
            {"action": "external_directory", "resource": "*", "effect": "deny"},
            {"action": "external_directory", "resource": "/tmp/*", "effect": "allow"},
        ])

    def test_container_pins_openai_models_for_every_project_agent(self):
        container = json.loads((ROOT / "docker" / "opencode.json").read_text())
        project = json.loads((ROOT / "opencode.json").read_text())
        self.assertTrue(container["model"].startswith("openai/"))
        for agent in project["agents"]:
            self.assertTrue(
                container["agents"][agent]["model"].startswith("openai/"), agent
            )


if __name__ == "__main__":
    unittest.main()

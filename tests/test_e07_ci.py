import re
import subprocess
import tempfile
import unittest
from pathlib import Path


WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci.yml"


class CIWorkflowTests(unittest.TestCase):
    def test_next_env_is_generated_and_ignored(self):
        root = WORKFLOW.parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo / ".gitignore").write_text((root / ".gitignore").read_text())
            result = subprocess.run(
                ["git", "check-ignore", "--no-index", "chat/next-env.d.ts"],
                cwd=repo, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_minimal_workflow_configuration(self):
        self.assertTrue(WORKFLOW.is_file(), "CI workflow is missing")
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertRegex(workflow, r"(?m)^on: \[push, pull_request\]$")
        self.assertRegex(workflow, r"(?m)^permissions:\n  contents: read$")
        self.assertRegex(workflow, r"(?m)^    runs-on: ubuntu-latest$")
        self.assertIn(
            "uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683",
            workflow,
        )
        self.assertRegex(workflow, r"(?m)^      - run: python -m unittest discover -s tests$")
        self.assertEqual(len(re.findall(r"(?m)^\s*- uses:", workflow)), 2)

    def test_chat_ci_installs_tests_and_builds_with_node_22(self):
        workflow = WORKFLOW.read_text(encoding="utf-8")
        self.assertRegex(workflow, r"uses: actions/setup-node@[0-9a-f]{40}")
        self.assertRegex(workflow, r"(?m)^\s+node-version: ['\"]?22['\"]?$")
        self.assertRegex(workflow, r"(?m)^      - run: npm ci\n        working-directory: chat$")
        self.assertRegex(workflow, r"(?m)^      - run: npm test\n        working-directory: chat$")
        self.assertRegex(workflow, r"(?m)^      - run: npm run build\n        working-directory: chat$")


if __name__ == "__main__":
    unittest.main()

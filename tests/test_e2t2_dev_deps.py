"""Desenvolvedor recebe chat/node_modules da instalação da base, sem publicá-lo."""
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import importlib.util

spec = importlib.util.spec_from_file_location(
    "e2t2_deps_flow", Path(__file__).resolve().parents[1] / "scripts" / "run_e08.py")
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


def installing(status):
    def fake(workspace, archive, number, artifacts, commands):
        (artifacts / "node_modules" / "react").mkdir()
        (artifacts / "node_modules" / "react" / "index.js").write_text("ok")
        return {"status": status}
    return fake


class DeveloperDependenciesTests(unittest.TestCase):
    def workspace(self, tmp):
        workspace = Path(tmp) / "workspace"
        (workspace / "chat").mkdir(parents=True)
        (workspace / "chat" / "package.json").write_text("{}")
        return workspace

    def test_successful_install_leaves_node_modules_for_developer(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = self.workspace(tmp)
            with patch.object(flow, "_run_validations", side_effect=installing("sucesso")):
                flow.install_base(workspace, None)
            self.assertEqual((workspace / "chat/node_modules/react/index.js").read_text(), "ok")

    def test_failed_install_copies_nothing_and_stops(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = self.workspace(tmp)
            with patch.object(flow, "_run_validations", side_effect=installing("falha")), \
                    self.assertRaises(flow.HostFailure) as raised:
                flow.install_base(workspace, None)
            self.assertEqual(raised.exception.codigo, "INFRA_INSTALL_FAILED")
            self.assertFalse((workspace / "chat/node_modules").exists())

    def test_preexisting_node_modules_in_base_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = self.workspace(tmp)
            (workspace / "chat/node_modules").symlink_to(tmp)
            with patch.object(flow, "_run_validations", side_effect=installing("sucesso")) as run, \
                    self.assertRaises(flow.HostFailure):
                flow.install_base(workspace, None)
            run.assert_not_called()

    def test_node_modules_is_never_publishable(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            repo, workspace = Path(tmp) / "repo", Path(tmp) / "workspace"
            # Sem depender do .git do projeto: o desenvolvedor e as validações rodam sem ele.
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (workspace / "chat").mkdir(parents=True)
            (workspace / ".gitignore").write_text((root / ".gitignore").read_text())
            (workspace / "chat/node_modules/react").mkdir(parents=True)
            (workspace / "chat/node_modules/react/index.js").write_text("ok")
            (workspace / "chat/novo.txt").write_text("x")
            files = flow.files_in(workspace, repo)
        self.assertIn(Path("chat/novo.txt"), files)
        self.assertFalse(any("node_modules" in str(path) for path in files))


if __name__ == "__main__":
    unittest.main()

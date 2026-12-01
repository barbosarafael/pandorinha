#!/usr/bin/env python3
"""Executa uma demanda em cópia isolada e publica o resultado no host."""
import argparse
import os
import re
import shutil
import stat
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "barbosarafael/pandorinha"


def valid_branch(name):
    return bool(
        name != "main"
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", name)
        and ".." not in name
        and "//" not in name
        and all(part and not part.startswith(".") and not part.endswith((".", ".lock"))
                for part in name.split("/"))
    )


def files_in(root):
    files = {}
    for directory, dirs, names in os.walk(root, followlinks=False):
        path = Path(directory)
        for name in dirs + names:
            item = path / name
            relative = item.relative_to(root)
            if name == ".git":
                raise ValueError("Metadados Git não são permitidos no workspace")
            mode = item.lstat().st_mode
            if not (stat.S_ISDIR(mode) or stat.S_ISREG(mode)):
                raise ValueError(f"Arquivo especial não permitido: {relative}")
            if stat.S_ISREG(mode):
                files[relative] = item
    return files


def sync_workspace(source, target):
    incoming = files_in(source)
    # A cópia Git é do host e nunca é montada no contêiner.
    existing = {}
    for directory, dirs, names in os.walk(target, followlinks=False):
        if Path(directory) == target and ".git" in dirs:
            dirs.remove(".git")
        for name in names:
            item = Path(directory) / name
            existing[item.relative_to(target)] = item
    for relative, item in existing.items():
        if relative not in incoming:
            item.unlink()
    for relative, item in incoming.items():
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(item, destination)


def run(*args, cwd=None):
    subprocess.run(args, cwd=cwd, check=True)


def run_staging_git(*args, cwd):
    # Não permitir que .gitattributes da demanda acione filtros do host.
    env = os.environ.copy()
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args],
                   cwd=cwd, env=env, check=True)


def wait_checks(branch, attempts=60):
    for attempt in range(attempts):
        result = subprocess.run(
            ["gh", "pr", "checks", branch, "--repo", REPO],
            text=True, capture_output=True,
        )
        print(result.stdout, end="", flush=True)
        if result.returncode == 0 and result.stdout.strip():
            return
        output = (result.stdout + result.stderr).lower()
        if "pending" not in output and "no checks reported" not in output:
            raise RuntimeError(f"Falha ao verificar CI: {output}")
        if attempt + 1 < attempts:
            time.sleep(5)
    raise TimeoutError("CI não concluiu em cinco minutos")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="main", help="branch local e remota de base")
    parser.add_argument("--branch", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--demand", required=True, type=Path)
    args = parser.parse_args()
    if not valid_branch(args.branch) or (args.base != "main" and not valid_branch(args.base)):
        parser.error("branch inválida")
    if args.branch == args.base:
        parser.error("branch e base devem ser diferentes")
    demand = args.demand.read_text(encoding="utf-8").strip()
    if not demand:
        parser.error("demanda vazia")
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT).strip():
        parser.error("árvore local deve estar limpa")
    local = subprocess.check_output(["git", "rev-parse", args.base], cwd=ROOT).strip()
    remote = subprocess.check_output(
        ["git", "ls-remote", "https://github.com/" + REPO + ".git",
         "refs/heads/" + args.base], cwd=ROOT
    ).split()
    if not remote or remote[0] != local:
        parser.error("base local não corresponde à base remota")

    with tempfile.TemporaryDirectory(prefix="pandorinha-e08-") as tmp:
        repo, workspace = Path(tmp) / "repo", Path(tmp) / "workspace"
        run("git", "clone", "--no-local", "--branch", args.base, str(ROOT), str(repo))
        run("git", "remote", "remove", "origin", cwd=repo)
        run("git", "switch", "-c", args.branch, cwd=repo)
        shutil.copytree(repo, workspace, ignore=shutil.ignore_patterns(".git"))
        prompt = (
            "Implemente a demanda abaixo no workspace. Use os recursos ECC existentes "
            "quando aplicáveis e execute os testes relevantes. Não publique, não faça "
            "merge e não inclua credenciais ou dados operacionais. O workspace não tem Git.\n\n"
            + demand
        )
        run(
            "docker", "run", "--rm", "--user", f"{os.getuid()}:{os.getgid()}",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--pids-limit", "256", "--memory", "2g", "--read-only",
            "--tmpfs", "/tmp:rw,nosuid,nodev,size=256m",
            "--env", "HOME=/tmp", "--env", "XDG_DATA_HOME=/data",
            "--mount", "type=volume,src=pandorinha-e05-opencode-data,dst=/data,volume-nocopy",
            "--mount", f"type=bind,src={workspace},dst=/workspace",
            "--workdir", "/workspace", "pandorinha-e05:local",
            "run", "--standalone", "--model", "openai/gpt-6.1-terra", prompt,
        )
        sync_workspace(workspace, repo)
        run_staging_git("add", "-A", cwd=repo)
        if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=repo).returncode == 0:
            raise SystemExit("Nenhuma alteração para publicar.")
        run_staging_git("-c", "user.name=Pandorinha", "-c",
                        "user.email=pandorinha@users.noreply.github.com",
                        "commit", "-m", args.title, cwd=repo)
        body = ("Demanda executada no Docker com OpenCode e ECC; publicação no host. "
                "Revisão e merge humanos. CI deve ser conferido antes do merge.\n\n" + demand)
        # Executa o publicador confiável da cópia original, nunca o arquivo produzido.
        run("sh", str(ROOT / "scripts" / "publish_e07.sh"), args.branch, args.base,
            args.title, body, cwd=repo)
        wait_checks(args.branch)


if __name__ == "__main__":
    main()

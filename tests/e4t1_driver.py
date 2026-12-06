#!/usr/bin/env python3
"""E4-T1: executa o main() real do host com fakes só nas bordas externas.

Modo host (padrão): recebe os argumentos do run_e08.py, troca Docker, rede e gh por fakes
e chama flow.main(). Modo `agent`: é o cliente OpenCode falso, iniciado pelo run_opencode
real (JSONL no stdout, arquivos de saída no workspace).
O roteiro vem de E4T1_SCRIPT (JSON) e o estado/log de E4T1_STATE (diretório).
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve()
REAL_ROOT = HERE.parents[1]
STATE = Path(os.environ.get("E4T1_STATE", "."))
DEFAULT_ATTEMPT = {"dev": "ok", "gates": "ok", "review": "APROVADO", "tokens": "completo"}
CALLS = "calls.jsonl"


def script():
    return json.loads(Path(os.environ["E4T1_SCRIPT"]).read_text())


def log(entry):
    with (STATE / CALLS).open("a") as target:
        target.write(json.dumps(entry, ensure_ascii=False) + "\n")


def calls():
    path = STATE / CALLS
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def attempt_for(task, index):
    attempts = script().get("attempts", {}).get(task, [])
    return {**DEFAULT_ATTEMPT, **(attempts[index] if index < len(attempts) else {})}


def emit(event):
    print(json.dumps(event), flush=True)


def plan_json(ids, invalid=False):
    tasks = []
    for position, task_id in enumerate(ids):
        covers = ["C1", "C2"] if len(ids) == 1 else (["C2"] if position == 1 else ["C1"])
        tasks.append({"id": task_id, "titulo": f"Título {task_id}", "objetivo": "o", "escopo": "e",
                      "criterios": ["c"], "dependencias": [], "atende": covers,
                      "complexidade": "baixa"})
    if invalid:
        tasks[0]["atende"] = ["C1"]
        tasks = tasks[:1]  # C2 sem task: o plano é rejeitado pelo host
    return {"status": "plano", "tasks": tasks}


def emit_steps(session):
    for step in (1, 2):
        emit({"type": "step_finish", "sessionID": session,
              "part": {"id": f"prt_{uuid.uuid4().hex[:10]}", "cost": 0,
                       "tokens": {"input": 10 * step, "output": 5, "reasoning": 1,
                                  "cache": {"read": 100, "write": 0}}}})


def agent_main(workspace, agent, output, session, model, prompt):
    """Cliente OpenCode falso: um processo por chamada, como o `docker run` real."""
    workspace, config = Path(workspace), script()
    session = session or "ses_" + uuid.uuid4().hex[:12]
    wanted = re.search(r"\.pandorinha-saida/(parecer-[\w.-]+|plano|arquitetura)\.json", prompt)
    task_match = re.search(r"Implemente somente a task (\w+)\.", prompt) or \
        re.search(r'Task atual \(dados[^)]*\): \{"id": "(\w+)"', prompt)
    task = task_match.group(1) if task_match else None
    if agent == "planner":
        role, name = "pm", "plano.json"
    elif agent == "architect":
        role, name = "arquiteto", "arquitetura.json"
    elif agent == "code-reviewer" and wanted and wanted.group(1) == "parecer-plano":
        role, name = "revisor_plano", "parecer-plano.json"
    elif agent == "code-reviewer":
        role, name = "revisor_final", wanted.group(1) + ".json"
    else:
        role, name = "desenvolvedor", None
    index = sum(1 for call in calls() if call["papel"] == role and call.get("task") == task)
    current = attempt_for(task, index) if task else dict(DEFAULT_ATTEMPT)
    if role == "pm":
        current["tokens"] = config.get("tokens_pm", "completo")
    log({"papel": role, "task": task, "sessao": session, "modelo": model,
         "continua": bool(sys.argv[5])})
    emit({"type": "text", "sessionID": session})
    if role == "desenvolvedor":
        behavior = current["dev"]
        if behavior == "timeout":
            if current["tokens"] == "completo":
                emit_steps(session)  # consumo parcial: a chamada morre depois de um passo
            time.sleep(60)
        if behavior == "erro":
            return 1
        (workspace / f"{task}.txt").write_text(f"{task} tentativa {index}\n")
        if behavior != "sem_relatorio":
            (workspace / ".pandorinha-resultado.json").write_text(json.dumps(
                {"status": "sucesso", "etapa": "implementação", "motivo": "feito"}))
    else:
        out = Path(output)
        if role == "pm":
            behavior = config.get("pm", "ok")
            if behavior == "erro":
                return 1
            data = plan_json(config["tasks"], behavior == "invalido")
        elif role == "arquiteto":
            data = {"parecer": config.get("architect", "APROVADO"), "motivo": "ok",
                    "orientacoes": "orientação"}
        elif role == "revisor_plano":
            data = {"parecer": config.get("plan_review", "APROVADO"), "motivo": "ok"}
        else:
            verdict = current["review"]
            data = {"parecer": verdict, "motivo": "m",
                    "achados": ["a.txt: problema"] if verdict == "BLOQUEADO" else []}
            if verdict == "invalido":
                data = {"parecer": "XPTO"}
        if not (role == "revisor_final" and current["review"] == "ausente"):
            (out / name).write_text(json.dumps(data))
    if current["tokens"] == "completo":
        emit_steps(session)
    return 0


# Publicador de teste: registra, falha sob demanda e publica no remoto local (E4-T2).
PUBLISHER = """set -eu
printf "publicado %s\\n" "$1" >> "$E4T1_STATE/publish.log"
test ! -e "$E4T1_STATE/publish_fail" || { echo "push rejeitado" >&2; exit 1; }
git init -q --bare "$E4T1_STATE/remote.git"
git remote add origin "$E4T1_STATE/remote.git"
git push -q origin "HEAD:refs/heads/$1"
"""

# `gh` falso: `pr checks` devolve as respostas do roteiro em ordem (a última se repete).
GH = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
state = Path(os.environ["E4T1_STATE"])
with (state / "gh.log").open("a") as log:
    log.write(" ".join(sys.argv[1:3]) + "\\n")
if sys.argv[1:3] == ["pr", "view"]:
    print("https://github.com/barbosarafael/pandorinha/pull/1")
elif sys.argv[1:3] == ["pr", "checks"]:
    answers = json.loads(Path(os.environ["E4T1_SCRIPT"]).read_text()).get(
        "checks", [{"rc": 0, "out": "test\\tpass\\t1s\\thttp://x\\n"}])
    seen = (state / "gh.log").read_text().splitlines().count("pr checks")
    answer = answers[min(seen, len(answers)) - 1]
    sys.stdout.write(answer["out"])
    sys.stderr.write(answer.get("err", ""))
    sys.exit(answer["rc"])
"""


def make_root(base):
    """Repositório Git temporário no lugar do ROOT: o clone do host nunca toca o real."""
    root = base / "root"
    for path, text in (("chat/package.json", "{}\n"), ("chat/package-lock.json", "{}\n"),
                       ("tests/.keep", ""), (".gitignore", "node_modules\n"),
                       ("scripts/publish_e07.sh", PUBLISHER)):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text)
    git = ["git", "-c", "user.name=T", "-c", "user.email=t@example.invalid"]
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "base"]):
        subprocess.run([*git, *args], cwd=root, check=True)
    return root


def make_gh(base):
    """Grava o `gh` falso como script Python, sem bit de execução: o contêiner do E08 monta
    /tmp com noexec. Só `subprocess.run(["gh", ...])` do host é redirecionado (`GhRedirect`),
    que é o único formato de chamada de `run_e08.py`; outra forma exigiria ampliar o proxy."""
    gh = base / "gh.py"
    gh.write_text(GH)
    return gh


class GhRedirect:
    """Proxy de `subprocess` para o módulo do host: `gh ...` roda `python gh.py ...`."""

    def __init__(self, real, gh):
        self._real, self._gh = real, gh

    def __getattr__(self, name):
        return getattr(self._real, name)

    def run(self, args, *rest, **kwargs):
        if isinstance(args, (list, tuple)) and args and args[0] == "gh":
            args = [sys.executable, str(self._gh), *args[1:]]
        return self._real.run(args, *rest, **kwargs)


def host_main():
    spec = importlib.util.spec_from_file_location("flow", REAL_ROOT / "scripts" / "run_e08.py")
    flow = importlib.util.module_from_spec(spec)
    sys.modules["flow"] = flow
    spec.loader.exec_module(flow)
    config = script()
    base = Path(tempfile.mkdtemp(prefix="e4t1-"))
    flow.ROOT = make_root(base)
    gh = make_gh(base)
    counts = {}

    if config.get("publish_fail"):
        (STATE / "publish_fail").write_text("")

    def check_infrastructure():
        if config.get("infra"):
            raise flow.infrastructure_failure(config["infra"])

    def opencode_command(workspace, prompt, session, name=None, agent=None, output=None, *, model):
        return [sys.executable, str(HERE), "agent", str(workspace), agent or "", str(output or ""),
                session or "", model, prompt]

    def run_validations(workspace, archive, number, *args, **kwargs):
        task = number.rsplit("-", 1)[0]
        index = counts[task] = counts.get(task, -1) + 1
        log({"papel": "gates", "task": task, "numero": number})
        verdict = attempt_for(task, index)["gates"]
        if verdict == "ok":
            return {"status": "sucesso", "etapa": "testes", "motivo": "validações concluídas"}
        return {"status": "falha", "etapa": "testes", "motivo": "testes falharam"}

    with patch.object(flow, "prepare_base"), patch.object(flow, "install_base"), \
            patch.object(flow, "check_infrastructure", check_infrastructure), \
            patch.object(flow, "opencode_command", opencode_command), \
            patch.object(flow, "verify_session"), \
            patch.object(flow, "stop_opencode_container", return_value=True), \
            patch.object(flow, "run_validations", run_validations), \
            patch.object(flow, "subprocess", GhRedirect(flow.subprocess, gh)), \
            patch.object(flow.time, "sleep"), \
            patch.object(flow, "TASK_TIMEOUT_SECONDS", config.get("timeout_s", 60)):
        flow.main()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "agent":
        sys.exit(agent_main(*sys.argv[2:8]))
    host_main()

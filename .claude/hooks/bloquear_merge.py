#!/usr/bin/env python3
"""Impede o Claude Code de fazer merge de PR ou de enviar direto para a main.
É uma barreira contra enganos, não uma garantia: proteja também a main no GitHub."""
import json, re, shlex, subprocess, sys

PROTEGIDAS = {"main", "master"}


def bloquear(motivo):
    print(f"Pandorinha bloqueou: {motivo}. Só a pessoa dona do produto faz isso.", file=sys.stderr)
    sys.exit(2)


def sem_heredoc(cmd):
    """Remove o texto de heredocs entre aspas (dados), exceto quando alimentam um shell."""
    saida, fim = [], None
    for linha in cmd.split("\n"):
        if fim:
            if linha.strip() == fim:
                fim = None
            continue
        saida.append(linha)
        m = re.search(r"<<-?\s*(['\"])(\w+)\1", linha)
        if m and not re.search(r"\b(bash|sh|zsh)\b", linha):
            fim = m.group(2)
    return "\n".join(saida)


def branch_atual(cwd):
    r = subprocess.run(["git", "branch", "--show-current"], cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip()


def verificar(cmd, cwd):
    cmd = sem_heredoc(cmd).replace("\\\n", " ")
    trocou_para_main = False
    for parte in re.split(r"&&|\|\||[;|\n&()`]", cmd):
        try:
            p = shlex.split(parte)
        except ValueError:
            p = parte.split()
        texto = " ".join(p)
        if re.search(r"\bgh\b.*\bpr\b.*\bmerge\b", texto):
            bloquear("merge de PR")
        if re.search(r"\bgh\b.*\bapi\b.*(merge|git/refs)", texto):
            bloquear("merge ou alteração de branch pela API")
        if "git" not in p:
            continue
        resto = p[p.index("git") + 1:]
        if ("switch" in resto or "checkout" in resto) and PROTEGIDAS & set(resto):
            trocou_para_main = True
        if "push" not in resto:
            continue
        args = resto[resto.index("push") + 1:]
        opcoes = [a for a in args if a.startswith("-")]
        alvos = [a for a in args if not a.startswith("-")][1:]
        if any(o.startswith("--force") or o in ("-f", "--all", "--mirror") for o in opcoes):
            bloquear("force push ou push de todas as branches")
        destinos = [a.lstrip("+").split(":")[-1].removeprefix("refs/heads/") for a in alvos]
        if PROTEGIDAS & set(destinos) or any(a.startswith("+") for a in alvos):
            bloquear("push para a main")
        if (not destinos or "HEAD" in destinos) and (trocou_para_main or branch_atual(cwd) in PROTEGIDAS):
            bloquear("push estando na main")


def main():
    try:
        d = json.load(sys.stdin)
        ferramenta = d.get("tool_name", "")
        if ferramenta.startswith("mcp__") and "merge" in ferramenta.lower():
            bloquear("merge por conector")
        if ferramenta == "Bash":
            verificar(d.get("tool_input", {}).get("command", ""), d.get("cwd") or ".")
    except SystemExit:
        raise
    except Exception as erro:
        print(f"Pandorinha: não consegui verificar o comando ({erro}).", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Impede o Claude Code de fazer merge de PR ou de enviar direto para a main.
É uma barreira contra enganos, não uma garantia: proteja também a main no GitHub."""
import json, re, shlex, subprocess, sys

PROTEGIDAS = {"main", "master"}
# Um shell (com ou sem caminho), suas opções e o -c (sozinho ou junto, como -lc).
SHELL_C = re.compile(
    r"(?<![\w./-])(?:[\w./-]*/)?(?:bash|sh|zsh)"
    r"(?:[ \t]+(?:[-+][oO][ \t]+\w+|--[\w-]+|-[a-bd-zA-Z]+))*"
    r"[ \t]+-[a-zA-Z]*c[a-zA-Z]*(?:[ \t]+-[-a-zA-Z]*)*[ \t]+"
)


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


def cria_pr(p):
    """Diz se o comando é um `gh pr create`: nele, merge é só texto do título ou da descrição."""
    if not p or p[0].rsplit("/", 1)[-1] != "gh":
        return False
    resto = p[3:] if p[1:2] in (["-R"], ["--repo"]) else p[1:]
    return resto[:2] == ["pr", "create"]


def abrir_shells(cmd):
    """Troca cada `bash -c "..."` (ou sh, zsh) pelo comando de dentro, para valerem as mesmas regras."""
    pos = 0
    while m := SHELL_C.search(cmd, pos):
        if cmd.startswith((";", "&", "|", "(", ")"), m.end()):  # separador não é o comando do -c
            pos = m.end()
            continue
        leitor = shlex.shlex(cmd[m.end():], posix=True, punctuation_chars=True)
        leitor.whitespace_split = True
        leitor.commenters = ""
        try:
            dentro = leitor.get_token()
        except ValueError:  # aspas sem fechar: não há comando para abrir
            dentro = None
        if not dentro:
            pos = m.end()
            continue
        depois = cmd[m.end() + leitor.instream.tell():]
        cmd = f"{cmd[:m.start()]}\n{sem_heredoc(dentro)}\n{depois}"
        pos = m.start()  # o que foi aberto pode ter outro shell dentro
    return cmd


def verificar(cmd, cwd):
    # Linhas unidas por barra ou `${` podem esconder um comando: na dúvida, não há isenção.
    isenta_pr = "\\\n" not in cmd and "${" not in cmd
    cmd = abrir_shells(sem_heredoc(cmd).replace("\\\n", " "))
    trocou_para_main = False
    for parte in re.split(r"&&|\|\||[;|\n&()`]", cmd):
        try:
            p = shlex.split(parte)
        except ValueError:
            p = parte.split()
        texto = " ".join(p)
        if not (isenta_pr and cria_pr(p)) and re.search(r"\bgh\b.*\bpr\b.*\bmerge\b", texto):
            bloquear("merge de PR")
        if re.search(r"\bgh\b.*\bapi\b.*(merge|git/refs)", texto):
            bloquear("merge ou alteração de branch pela API")
        git = next((i for i, a in enumerate(p) if a.rsplit("/", 1)[-1] == "git"), None)
        if git is None:
            continue
        resto = p[git + 1:]
        if ("switch" in resto or "checkout" in resto) and PROTEGIDAS & set(resto):
            trocou_para_main = True
        if "push" not in resto:
            continue
        args = resto[resto.index("push") + 1:]
        opcoes = [a for a in args if a.startswith("-")]
        alvos = [a for a in args if not a.startswith("-")][1:]
        # -f pode vir junto de outras (-uf); depois de um -o o resto é valor, não opção.
        if any(o.startswith("--force") or o in ("--all", "--mirror") or re.match(r"-[^-o]*f", o) for o in opcoes):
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

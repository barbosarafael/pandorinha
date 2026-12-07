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
    """Remove o texto de heredocs entre aspas (dados), exceto quando alimentam um shell.
    Lê o comando como o shell: `<<` entre aspas ou em comentário é só texto.
    Na dúvida, para de esconder e todas as linhas restantes são examinadas."""
    saida, pendentes = [], []  # pendentes: (fim, é <<-, esconde, nível)
    pilha = []  # o que está aberto: aspas duplas, "$(", "<(" (também o >( ) ou "("
    inicio = i = 0  # início do trecho ainda não copiado e posição de leitura
    palavra_nova = True
    while i < len(cmd):
        em_aspas = bool(pilha) and pilha[-1] == '"'
        c, resto = cmd[i], cmd[i:i + 3]
        comeco, palavra_nova = palavra_nova, False
        if c == "\\":
            palavra_nova = comeco and cmd[i + 1:i + 2] == "\n"  # linha unida não muda a palavra
            i += 2
        elif c == "`" or resto.startswith("${") or resto == "$((" or resto.startswith("$["):
            break
        elif resto.startswith("$("):
            pilha.append("$(")
            palavra_nova = True
            i += 2
        elif c == '"':
            if em_aspas:
                pilha.pop()
            else:
                pilha.append('"')
            i += 1
        elif em_aspas:
            i += 1
        elif c == "'":
            fecha = cmd.find("'", i + 1)
            if fecha < 0:
                break
            i = fecha + 1
        elif c == "#" and comeco:
            fim_linha = cmd.find("\n", i)
            i = len(cmd) if fim_linha < 0 else fim_linha
        elif resto == "<<<":
            palavra_nova = True
            i += 3
        elif resto.startswith("<<"):
            m = re.compile(r"""<<(-?)[ \t]*(['"])(\w+)\2(?=[ \t\n;&|<>()]|$)""").match(cmd, i)
            # Sem aspas, formato incomum ou dentro de <( ) e >( ).
            if not m or "<(" in pilha:
                break
            # Dentro de $( ), só esconde se o marcador encerra a linha: o resto dela pode mudar onde o texto começa.
            if "$(" in pilha and not re.compile(r"[ \t]*(\n|$)").match(cmd, m.end()):
                break
            linha = cmd[cmd.rfind("\n", 0, i) + 1:].split("\n", 1)[0]
            esconde = not re.search(r"\b(bash|sh|zsh)\b", linha)
            pendentes.append((m.group(3), m.group(1), esconde, len(pilha)))
            i = m.end()
        # `$'`, conta com (( )), índice de lista e `case` mudam as regras de leitura.
        elif resto.startswith(("$'", "((")) or (comeco and re.match(r"case\s|\w+\[", cmd[i:])):
            break
        elif c == "(":
            antes = cmd[max(i - 2, 0):i]
            # `a=(`, `@(` e afins, ou linha unida antes do `(`: não dá para saber onde a palavra acaba.
            if antes == "\\\n" or antes.endswith(tuple("=@!?*+")):
                break
            pilha.append("<(" if antes.endswith(("<", ">")) else "(")  # <( e >(
            palavra_nova = True
            i += 1
        elif c == ")":
            if not pilha or any(nivel >= len(pilha) for *_, nivel in pendentes):
                break
            # Depois de $( ), <( ) ou >( ) a palavra continua: um `#` colado é texto.
            palavra_nova = pilha.pop() == "("
            i += 1
        elif c == "\n" and pendentes:
            i += 1
            for fim, tira_tab, esconde, nivel in pendentes:
                corpo = i
                while True:
                    if i >= len(cmd):  # sem a linha final: examina tudo
                        return "".join(saida) + cmd[inicio:]
                    quebra = cmd.find("\n", i)
                    prox = len(cmd) if quebra < 0 else quebra + 1
                    linha = cmd[i:prox].removesuffix("\n")
                    if tira_tab:
                        linha = linha.lstrip("\t")
                    i = prox
                    if linha == fim:
                        break
                    if nivel and re.match(rf"{fim}[ \t]*\)", linha):  # o shell pode fechar aqui
                        return "".join(saida) + cmd[inicio:]
                if esconde:
                    saida.append(cmd[inicio:corpo])
                    inicio = i
            pendentes = []
            palavra_nova = True
        else:
            palavra_nova = c in " \t\n;&|<>"
            i += 1
    return "".join(saida) + cmd[inicio:]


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

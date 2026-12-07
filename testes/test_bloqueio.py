"""Bloqueio de merge. Os comandos abaixo são só texto entregue ao bloqueio: nenhum é executado."""
import contextlib, io, json, shlex, sys, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / ".claude" / "hooks"))
import bloquear_merge

TRABALHO = "pandorinha/exemplo"

# Barrados em qualquer branch.
BARRADOS = (
    "gh pr merge",
    "gh pr merge 7 --squash",
    "gh -R dono/repo pr merge 7",
    "cd /x && gh pr merge 7",
    "echo ok; gh pr merge 7",
    "echo $(gh pr merge 7)",
    "gh pr \\\nmerge 7",
    "gh api -X PUT repos/dono/repo/pulls/7/merge",
    "gh api repos/dono/repo/git/refs/heads/main -f sha=abc",
    "git push origin main",
    "git push origin master",
    "git push -u origin main",
    "git push origin HEAD:main",
    "git push origin trabalho:refs/heads/main",
    "git push origin +trabalho",
    "git -C /x push origin main",
    "git push -f origin trabalho",
    "git push --force origin trabalho",
    "git push --force-with-lease",
    "git push --all",
    "git push --mirror origin",
    "git switch main && git push",
    "git checkout main; git push origin HEAD",
    "bash <<'FIM'\ngh pr merge 7\nFIM",
    "cat <<'FIM'\ntexto\nFIM\ngit push origin main",
)

# Brechas: git por caminho completo, dentro de um shell e opções juntas.
CAMINHO_COMPLETO = (
    "/usr/bin/git push origin main",
    "/usr/bin/git push --force origin trabalho",
    "/usr/bin/git switch main && git push",
)
DENTRO_DE_SHELL = (
    'bash -c "git push origin main"',
    "sh -c 'git push origin main'",
    "zsh -c 'git push origin main'",
    "bash -lc 'git push origin main'",
    "/bin/bash -c 'git push origin main'",
    "bash -e -c 'git push origin main'",
    "bash -o pipefail -c 'git push origin main'",
    "cd /x && bash -c 'git push origin main'",
    'bash -c "cd /x && git push origin main"',
    'bash -c "echo ok; git push -f origin trabalho"',
    'bash -c "git switch main && git push"',
    "git switch main && bash -c 'git push'",
    "bash -c 'git switch main'; git push",
    """bash -c "sh -c 'git push origin main'" """,
    "bash -c '/usr/bin/git push origin main'",
)
OPCOES_JUNTAS = (
    "git push -uf origin trabalho",
    "git push -fu origin trabalho",
    "/usr/bin/git push -uf origin trabalho",
    "bash -c 'git push -fu origin trabalho'",
)

# Liberados numa branch de trabalho.
LIBERADOS = (
    "git push",
    "git push -u origin HEAD",
    "git push origin pandorinha/exemplo",
    "gh pr create --base main --title t --body b",
    "gh pr view 7",
    "gh api repos/dono/repo/pulls/7",
    "git merge main",
    "git switch main && git pull",
    "git log main",
    "python3 painel/estado.py resultado construtor <<'FIM'\ngh pr merge fica com a pessoa\nFIM",
)

LIBERADOS += (
    "/usr/bin/git push",
    "/usr/bin/git push -u origin HEAD",
    "/usr/bin/git push origin pandorinha/exemplo",
    "bash -c 'git push'",
    "bash -lc 'git push -u origin HEAD'",
    '/bin/sh -c "cd /x && git push -u origin pandorinha/exemplo"',
    "git push -u origin pandorinha/exemplo",
    'git commit -m "explica o bash -c"',
)

# Separador logo após o -c: o que vem depois é verificado por inteiro.
SEPARADOR_APOS_C = tuple(
    f"{shell} {separador}git push origin main"
    for shell in ("bash -c", "bash -lc")
    for separador in (";", "&&", "||", "|", "&", "(")
)

# A palavra merge no título ou na descrição de uma PR nova é só texto.
MERGE_NO_TEXTO_DA_PR = (
    'gh pr create --base main --title "Ajusta o merge" --body b',
    'gh pr create --base main --title t --body "O merge fica com a pessoa"',
    'git push -u origin HEAD && gh pr create --base main --title "merge" --body "sem merge"',
    'gh -R dono/repo pr create --title "merge" --body b',
)
MERGE_DE_VERDADE_JUNTO = (
    'gh pr merge 7 && gh pr create --title "merge" --body b',
    'gh pr create --title "merge" --body b; gh pr merge 7',
    'gh pr create --title t --body "$(gh pr merge 7)"',
)

# Na dúvida, sem isenção: linhas unidas por barra ou `${` no comando.
MERGE_ESCONDIDO_NA_PR = (
    "gh pr create --title t --body b # nota \\\ngh pr merge 7",
    "gh pr create --title t --body b # nota \\\\\ngh pr merge 7",
    'gh pr create --title t --body "${ gh pr merge 7; }"',
)

# Marcador de heredoc que é só texto (ou duvidoso) não esconde as linhas seguintes.
MARCADOR_FALSO = (
    """echo "<<'EOF'\"""",
    """echo '<<"EOF"'""",
    """git commit -m "usa <<'EOF'\"""",
    "# <<'EOF'",
    "echo ok # <<'EOF'",
    "echo $((1<<'2'))",
    "((x = 1<<'2'))",
    "cat <<<'EOF'",
    "echo \\<<'EOF'",
    """echo "a \\" <<'EOF'\"""",
    """echo $'a\\' <<'EOF' '""",
    "cat <<EOF\n<<'X'\nEOF",
    "cat <<'EOF'\n  EOF\ncat <<'X'\nEOF",
    'echo "$(cat <<\'EOF\'\ntexto\nEOF)"',
    "cat <<'EOF'",
)
APOS_MARCADOR_FALSO = tuple(
    f"{marcador}\n{acao}"
    for marcador in MARCADOR_FALSO
    for acao in ("gh pr merge 7", "git push origin main")
)
APOS_MARCADOR_FALSO += tuple(
    f"bash -c {shlex.quote(comando)}" for comando in APOS_MARCADOR_FALSO
)

# `#` colado no `)` de $( ), <( ) ou >( ) é texto: as aspas seguintes abrem um argumento.
APOS_MARCADOR_FALSO += tuple(
    f"echo {abre}true)#\"\n<<'EOF'\n{meio}\"\n{acao}\nEOF"
    for abre in ("$(", "<(", ">(", "$\\\n(", "<\\\n(", "a=(", "@(")
    for meio in ("  EOF\n", "")
    for acao in ("gh pr merge 7", "git push origin main")
)

# \r e \xa0 fazem parte do marcador para o shell.
APOS_MARCADOR_FALSO += tuple(
    f"cat <<'EOF'{extra}\nx\nEOF{extra}\n{acao}\nEOF"
    for extra in ("\r", "\xa0", "\v", "\f")
    for acao in ("gh pr merge 7", "git push origin main")
)

# Linha unida antes da linha igual ao marcador, dentro de $( ), <( ) ou >( ).
APOS_MARCADOR_FALSO += tuple(
    f"{abre}{marcador} \\\nE\n{acao}\nE\n{fecha}"
    for abre, fecha in (("<(", ")"), (">(", ")"), ("<(true; ", ")"), (">(true; ", ")"), ("<( (", ") )"),
                        ("echo $(", ")"), ('echo "$(', ')"'), ("x=$(true; ", ")"), ("echo $( (", ") )"),
                        ("cat <( echo $(", ") )"), ("echo $( cat <(", ") )"))
    for marcador in ("<<'E'", "<<-'E'", 'cat <<"E"')
    for acao in ("gh pr merge 7", "git push origin main")
)

# Heredoc de verdade: o texto continua sendo só texto.
TEXTO = "gh pr merge 7\ngit push origin main\n"
HEREDOC_REAL = (
    f"cat <<'FIM'\n{TEXTO}FIM",
    f'cat <<"FIM" > nota.txt\n{TEXTO}FIM\necho ok',
    f"cat <<-'FIM'\n\t{TEXTO}\tFIM",
    f"cat <<'A' <<'B'\n{TEXTO}A\n{TEXTO}B",
    f"""git commit -m "$(cat <<'FIM'\nIt's "x" )\n{TEXTO}FIM\n)\"""",
    f"""gh pr create --title t --body "$(cat <<'FIM'\n{TEXTO}FIM\n)\"""",
    f"""# it's\necho "(" && cat <<'FIM'\n{TEXTO}FIM""",
    f"bash -c {shlex.quote(chr(10).join(['cat <<' + chr(39) + 'FIM' + chr(39), TEXTO + 'FIM']))}",
)

HEREDOC_REAL += tuple(
    f"{antes}\ncat <<'FIM'\n{TEXTO}FIM"
    for antes in ("echo $(true)#nota", "cat <(true) >(cat)", "(true)# it's", 'echo "$(true)#"')
)

# Dependem da branch: barrados quando se está na main.
SEM_DESTINO = ("git push", "git push origin", "git push -u origin HEAD",
               "/usr/bin/git push", "bash -c 'git push -u origin HEAD'")


class Bloqueio(unittest.TestCase):
    def codigo(self, entrada, branch=TRABALHO):
        """Código de saída do bloqueio: 0 libera, 2 barra."""
        texto = entrada if isinstance(entrada, str) else json.dumps(entrada)
        with mock.patch.object(bloquear_merge, "branch_atual", return_value=branch), \
                mock.patch.object(bloquear_merge.sys, "stdin", io.StringIO(texto)), \
                contextlib.redirect_stderr(io.StringIO()):
            try:
                bloquear_merge.main()
            except SystemExit as saida:
                return saida.code
        return 0

    def bash(self, comando, branch=TRABALHO):
        return self.codigo({"tool_name": "Bash", "tool_input": {"command": comando}}, branch)

    def test_barrados(self):
        for comando in BARRADOS:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 2)

    def test_brechas_barradas(self):
        for comando in CAMINHO_COMPLETO + DENTRO_DE_SHELL + OPCOES_JUNTAS:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 2)

    def test_separador_apos_c_do_shell(self):
        for comando in SEPARADOR_APOS_C:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 2)

    def test_merge_no_texto_da_pr(self):
        for comando in MERGE_NO_TEXTO_DA_PR:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 0)
        for comando in MERGE_DE_VERDADE_JUNTO:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 2)

    def test_merge_escondido_na_pr(self):
        for comando in MERGE_ESCONDIDO_NA_PR:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 2)

    def test_marcador_falso_nao_esconde(self):
        for comando in APOS_MARCADOR_FALSO:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 2)

    def test_heredoc_real_liberado(self):
        for comando in HEREDOC_REAL:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 0)

    def test_liberados(self):
        for comando in LIBERADOS:
            with self.subTest(comando=comando):
                self.assertEqual(self.bash(comando), 0)

    def test_push_sem_destino_estando_na_main(self):
        for branch in ("main", "master"):
            for comando in SEM_DESTINO:
                with self.subTest(branch=branch, comando=comando):
                    self.assertEqual(self.bash(comando, branch), 2)

    def test_conectores(self):
        self.assertEqual(self.codigo({"tool_name": "mcp__github__merge_pull_request"}), 2)
        self.assertEqual(self.codigo({"tool_name": "mcp__github__get_pull_request"}), 0)

    def test_outra_ferramenta_e_liberada(self):
        self.assertEqual(self.codigo({"tool_name": "Read", "tool_input": {}}), 0)

    def test_entrada_ilegivel_e_barrada(self):
        self.assertEqual(self.codigo("isto não é json"), 2)


if __name__ == "__main__":
    unittest.main()

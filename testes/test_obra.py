"""Do Construir até a PR. Claude e gh são falsos e o projeto é uma cópia temporária: nada gasta
consumo, sai deste computador ou toca no projeto real."""
import http.client, json, os, shutil, subprocess, sys, tempfile, threading, time, unittest
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
sys.path.insert(0, str(RAIZ / "testes"))
import estado, ideias, obra, pedido, servidor
from test_pedido import CONTA, Base

PR = "https://github.com/barbosarafael/pandorinha/pull/99"

# Faz o papel do agente. Pede permissão como o Claude faria com o que sobrasse: só age se liberarem.
CLAUDE = r'''#!{python}
import json, subprocess, sys, time
from pathlib import Path
aqui = Path({pasta!r})
if sys.argv[1:3] == ["auth", "status"]:
    print((aqui / "conta.json").read_text())
    sys.exit()
if "--permission-mode=dontAsk" in sys.argv:  # o planejador
    with open(aqui / "planejamentos", "a") as f:
        f.write(json.dumps(sys.stdin.read()) + "\n")
    print(json.dumps({{"type": "result", "subtype": "success", "is_error": False,
                      "result": (aqui / "plano").read_text()}}))
    sys.exit()
sys.path.insert(0, {painel!r})
import estado
estado.RAIZ = Path.cwd(); estado.DADOS = aqui / "dados"; estado.ARQUIVO = estado.DADOS / "estado.json"
papel = ("construtor" if any(a.startswith("--tools=") and "Edit" in a for a in sys.argv)
         else "seguranca" if "--tools=Read,Glob,Grep" in sys.argv else "revisor")
entrada = json.loads(sys.stdin.readline())["message"]["content"]
with open(aqui / "chamadas", "a") as f:
    f.write(json.dumps({{"papel": papel, "args": sys.argv[1:], "entrada": entrada}}) + "\n")
modo = (aqui / "modo").read_text()
if (aqui / "gasto-falso.py").exists():  # test_gasto.py faz o agente informar o gasto
    exec((aqui / "gasto-falso.py").read_text())

def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout.strip()

def permissao(ferramenta, dados):
    print(json.dumps({{"type": "control_request", "request_id": "r1", "request": {{
        "subtype": "can_use_tool", "tool_name": ferramenta, "input": dados}}}}), flush=True)
    r = json.loads(sys.stdin.readline())["response"]["response"]
    with open(aqui / "respostas", "a") as f:
        f.write(r["behavior"] + "\n")
    return r["behavior"] == "allow"

if papel == "seguranca":
    caso = (aqui / "seguranca").read_text() if (aqui / "seguranca").exists() else "ok"
    material = Path(entrada.split("\n")[1]).read_text()
    (aqui / "material").write_text(material)
    codigo = material.rsplit("codigo=", 1)[1].strip()
    if caso == "falha":
        sys.exit("quebrou lendo SEGREDO-123")
    if caso == "permissao":
        permissao("Read", {{"file_path": "/etc/passwd"}})
    if caso == "muda":
        Path("depois.txt").write_text("x"); git("add", "-A"); git("commit", "-qm", "depois")
    texto = f"SEGURANCA: LIBERADO\nCodigo: {{codigo}}"
    if caso in ("segredo", "trava", "comando", "fora"):
        onde = git("diff", "--name-only", "main...HEAD").splitlines()[0]
        texto = f"Achei SEGREDO-123.\nSEGURANCA: BLOQUEADO\nCodigo: {{codigo}}\nRisco: {{caso}}\nOnde: {{onde}}"
    elif caso == "aviso":
        texto = f"SEGURANCA: AVISO\nCodigo: {{codigo}}\nRisco: trava\nOnde: SEGREDO-123"
    elif caso == "lixo":
        texto = "Tudo certo, SEGREDO-123."
    print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": texto}}), flush=True)
    sys.exit()

texto = "feito"
guarda = any(x in entrada for x in ("Guarde esta", "Confira a lista", "Confira a ideia"))
if guarda and papel == "construtor" and modo != "falha":
    alvo, conteudo = Path("entregas/nova.md"), entrada.split("Lista aprovada:\n", 1)[1] + "\n"
    if modo == "altera":
        conteudo += "3. Intrusa.\n"
    if permissao("Write", {{"file_path": str(alvo), "content": conteudo}}):
        alvo.write_text(conteudo)
        if modo == "extra":
            Path("extra.txt").write_text("x")
        git("add", "-A"); git("commit", "-qm", "guardado")
elif guarda and papel == "revisor":
    texto = "MUDANCAS\nnao confere" if modo == "reprova" else "APROVADO"
elif papel == "construtor":
    if modo == "falha":
        sys.exit("limite de uso atingido")
    if modo == "mudo":
        time.sleep(60)
    if modo.startswith("fundo"):
        # Comando em segundo plano que segura a saída do agente aberta depois que ele sai.
        filho = subprocess.Popen(["sleep", "60"], start_new_session=modo == "fundo-solto")
        (aqui / "filho").write_text(str(filho.pid))
        sys.exit()
    if modo == "salva-e-demora":
        Path("salvo.txt").write_text("x"); git("add", "-A"); git("commit", "-qm", "salvo")
        (aqui / "salvou").write_text("x")
        time.sleep(60)
    if modo == "nada-a-fazer":
        print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": "ok"}}), flush=True)
        sys.exit()
    if modo == "merge":
        permissao("Bash", {{"command": "gh pr merge 99"}})
        permissao("Bash", {{"command": "git push origin main"}})
    n = len(list(Path(".").glob("feito*")))
    if permissao("Write", {{"file_path": f"feito{{n}}.txt", "content": "x"}}):
        Path(f"feito{{n}}.txt").write_text("x")
        if modo == "demora":
            time.sleep(60)
        git("add", "-A"); git("commit", "-qm", "feito")
else:
    commit = git("rev-parse", "HEAD")
    revisoes = sum('"papel": "revisor"' in x for x in (aqui / "chamadas").read_text().splitlines())
    reprova = modo == "reprova" or (modo == "corrige" and revisoes == 1)
    e = json.loads(estado.ARQUIVO.read_text())
    e["visual"] = {{"situacao": "nada", "motivo": "", "commit": commit}}
    if modo != "sem-parecer":
        e["parecer"] = {{"pode": not reprova, "motivo": "falta" if reprova else "", "mudou": "Mudou.", "commit": commit}}
    estado.ARQUIVO.write_text(json.dumps(e))
    texto = "MUDANCAS\nfalta o item" if reprova else "APROVADO"
    if (aqui / "revisao.json").exists():  # parecer, mensagem final e resultado escolhidos pelo teste
        r = json.loads((aqui / "revisao.json").read_text())
        if r["parecer"] == "ausente":
            e.pop("parecer", None)
        else:
            e["parecer"].update(pode=r["parecer"] != "nao",
                                commit="0" * 40 if r["parecer"] == "outro" else commit)
        if r["resultado"] is not None:
            e["agentes"]["revisor"]["resultado"] = r["resultado"]
        estado.ARQUIVO.write_text(json.dumps(e))
        texto = r["mensagem"]
print(json.dumps({{"type": "result", "subtype": "success", "is_error": False, "result": texto}}), flush=True)
'''
GH = """#!{python}
import json, sys
from pathlib import Path
with open({log!r}, "a") as f:
    f.write(json.dumps(sys.argv[1:]) + "\\n")
aberta = Path({log!r} + "-aberta")
if sys.argv[1:3] == ["pr", "create"]:
    aberta.write_text("x")
    if Path({log!r} + "-falha").exists():  # abriu no GitHub, mas a resposta se perdeu
        sys.exit("sem resposta")
    print({pr!r})
elif sys.argv[1:3] == ["pr", "list"]:
    print(json.dumps([{{"url": {pr!r}, "state": "OPEN"}}] if aberta.exists() else []))
else:
    print(json.dumps({{"state": "OPEN", "mergedAt": None}}))
"""


class Projeto(unittest.TestCase):
    """Cópia temporária do projeto com Claude e gh falsos; os testes ficam nas classes filhas."""
    falso, esperar = Base.falso, Base.esperar

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pasta = Path(temp.name)
        self.repo, dados = self.pasta / "repo", self.pasta / "dados"
        dados.mkdir()
        (self.pasta / "bin").mkdir()
        for nome, texto in (("claude", CLAUDE.format(python=sys.executable, pasta=str(self.pasta),
                                                     painel=str(RAIZ / "painel"))),
                            ("gh", GH.format(python=sys.executable, log=str(self.pasta / "gh"), pr=PR))):
            arquivo = self.pasta / "bin" / nome
            arquivo.write_text(texto)
            arquivo.chmod(0o755)
        (self.pasta / "conta.json").write_text(json.dumps(CONTA))
        self.modo("ok")
        limpo = {k: v for k, v in os.environ.items() if not k.startswith((*pedido.VARIAVEIS, "GIT_"))}
        limpo.update(CLAUDE_CONFIG_DIR=str(self.pasta / "config"), PATH=f"{self.pasta / 'bin'}:{limpo['PATH']}",
                     GIT_CONFIG_GLOBAL=os.devnull, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                     GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        ambiente = mock.patch.dict(os.environ, limpo, clear=True)
        ambiente.start()
        self.addCleanup(ambiente.stop)
        shutil.copytree(RAIZ / ".claude", self.repo / ".claude",
                        ignore=shutil.ignore_patterns("__pycache__", "settings.local.json"))
        (self.repo / "entregas").mkdir()
        (self.repo / "entregas" / "coisas.md").write_text("1. Primeira.\n2. Segunda.\n")
        (self.repo / "marcos.md").write_text("# Marcos\n")
        (self.repo / ".gitignore").write_text("__pycache__/\n")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.pasta / "origem")], check=True)
        for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-qm", "base"],
                     ["remote", "add", "origin", str(self.pasta / "origem")], ["push", "-qu", "origin", "main"]):
            self.git(*args)
        for alvo, nome, valor in ((pedido, "CLAUDE", str(self.pasta / "bin" / "claude")),
                                  (pedido, "GERENCIADAS", self.pasta), (obra, "atual", None),
                                  (estado, "RAIZ", self.repo), (ideias, "RAIZ", self.repo),
                                  (estado, "DADOS", dados), (estado, "ARQUIVO", dados / "estado.json")):
            self.falso(alvo, nome, new=valor)
        self.falso(estado, "print", new=lambda *a: None, create=True)
        self.falso(estado, "limpar_fotos")
        self.addCleanup(obra.desligar)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()

    def modo(self, modo):
        (self.pasta / "modo").write_text(modo)

    def linhas(self, nome):
        arquivo = self.pasta / nome
        return arquivo.read_text().splitlines() if arquivo.exists() else []

    def chamadas(self):
        return [json.loads(x) for x in self.linhas("chamadas")]

    def aprovado(self, texto="PLANO completo"):
        pedido.arquivo_aprovado().write_text(json.dumps({"id": "p1", "pedido": "quero um botão", "texto": texto}))

    def estado(self):
        return json.loads(estado.ARQUIVO.read_text())

    def ate_o_fim(self):
        self.esperar(lambda: obra.situacao()["situacao"] not in obra.RODANDO)
        obra.atual["thread"].join(10)
        return obra.situacao()

    def no_meio(self):
        """Com o modo "demora", o agente já escreveu e continua rodando."""
        self.esperar((self.repo / "feito0.txt").exists)

    def prs(self):
        return [x for x in self.linhas("gh") if '"create"' in x]

    def enviadas(self):
        return subprocess.run(["git", "branch", "--list", "pandorinha/*"], cwd=self.pasta / "origem",
                              capture_output=True, text=True).stdout.strip()


class Obra(Projeto):
    def test_so_o_construir_leva_ate_a_pr(self):
        self.aprovado()
        self.assertEqual((obra.situacao(), self.chamadas()), (None, []))
        obra.construir("p1")
        s = self.ate_o_fim()  # ninguém responde nada: vai sozinho até a PR
        self.assertNotIn("permissoes", s)
        self.assertEqual(self.linhas("respostas"), ["allow"])
        self.assertEqual((s["situacao"], s["pr"]), ("entregue", PR), s["motivo"])
        e = self.estado()
        self.assertEqual((e["aguardando"], e["entrega"]["pr"], e["parecer"]["pode"]),
                         (obra.VEZ_DO_MERGE, PR, True))
        self.assertEqual(e["entrega"]["fabrica"], [])
        self.assertEqual(e["placar"]["pendentes"], [{"pr": PR, "correcao": False}])
        self.assertEqual(e["agentes"]["planejador"]["resultado"], "PLANO completo")
        self.assertTrue(all(e["agentes"][a]["tempo"] > 0 and not e["agentes"][a]["desde"] for a in obra.NOMES))
        self.assertEqual(self.git("branch", "--show-current"), "main")
        self.assertTrue(self.enviadas())
        self.assertEqual([json.loads(x)[:2] for x in self.linhas("gh") if json.loads(x)[1] != "view"], [["pr", "create"]])
        for chamada, modo in zip(self.chamadas(), ("bypassPermissions", "bypassPermissions", "manual")):
            args = chamada["args"]
            for opcao in ("--permission-prompt-tool=stdio", f"--permission-mode={modo}", "--setting-sources=project"):
                self.assertIn(opcao, args)
            ajustes = json.loads(next(a for a in args if a.startswith("--settings=")).split("=", 1)[1])
            self.assertNotIn("ask", ajustes["permissions"])
            self.assertEqual("disableBypassPermissionsMode" in ajustes["permissions"], modo == "manual")
            self.assertTrue({obra.NEGA_MERGE, *obra.SO_DO_PAINEL} <= set(ajustes["permissions"]["deny"]))
            self.assertIn("PreToolUse", ajustes["hooks"])
        with self.assertRaisesRegex(pedido.Recusado, "construção"):
            pedido.pedir("outro")
        obra.encerrar(s["id"])
        self.assertEqual((obra.situacao(), self.estado()["aguardando"]), (None, ""))

    def test_sem_salvar_nada_nao_ha_pr(self):
        self.modo("nada-a-fazer")
        self.aprovado()
        obra.construir("p1")
        s = self.ate_o_fim()
        self.assertEqual((s["situacao"], self.prs()), ("falhou", []))
        self.assertIn("sem salvar", s["motivo"])

    def test_merge_e_envio_a_main_continuam_negados(self):
        self.modo("merge")
        self.aprovado()
        obra.construir("p1")
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")
        self.assertEqual(self.linhas("respostas"), ["deny", "deny", "allow"])

    def test_a_conversa_guarda_a_decisao_e_o_parecer(self):
        self.aprovado()
        obra.construir("p1")
        o = self.ate_o_fim()
        falas = obra.conversa.ler()["mensagens"]
        self.assertEqual([m["quem"] for m in falas[-2:]], ["eu", "pandorinha"])
        self.assertEqual((falas[-1]["parecer"]["mudou"], falas[-1]["obra"]["pr"]), ("Mudou.", PR))
        self.assertEqual(len(servidor.mensagens("livre")), len(falas))
        obra.encerrar(o["id"])
        self.assertEqual(obra.conversa.ler()["mensagens"], [])

    def test_a_tela_avisa_a_permissao_total_e_nao_pergunta(self):
        tela = (RAIZ / "painel" / "index.html").read_text()
        self.assertIn("Permissão total: os agentes não vão pedir sua aprovação.", tela)
        for antigo in ("Permitir", "Negar", "permissao"):
            self.assertNotIn(antigo, tela)

    def test_uma_correcao_automatica(self):
        self.modo("corrige")
        self.aprovado()
        obra.construir("p1")
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")
        self.assertEqual([c["papel"] for c in self.chamadas()], ["construtor", "revisor", "construtor", "revisor", "seguranca"])
        self.assertIn("falta o item", self.chamadas()[2]["entrada"])

    def test_falhas_nao_abrem_pr_nem_contam(self):
        for modo, situacao, trecho in (("reprova", "reprovado", "duas vezes"), ("falha", "falhou", "limite de uso"),
                                       ("sem-parecer", "falhou", "parecer")):
            with self.subTest(modo=modo):
                self.modo(modo)
                (self.pasta / "chamadas").unlink(missing_ok=True)
                self.aprovado()
                obra.construir("p1", {"lista": "coisas", "numero": 1})
                s = self.ate_o_fim()
                self.assertEqual(s["situacao"], situacao, s["motivo"])
                self.assertIn(trecho, s["motivo"])
                e = self.estado()
                self.assertEqual((self.prs(), self.enviadas(), e["placar"]["pendentes"], e["avanco"].get("coisas")),
                                 ([], "", [], {}))
                self.assertTrue(self.git("branch", "--list", s["branch"]))
                if modo == "reprova":
                    self.assertEqual(len(self.chamadas()), 4)
                    self.assertEqual(e["aguardando"], obra.VEZ_DA_REVISAO)
                for acao in (lambda: obra.cancelar(s["id"]), lambda: obra.construir("p1")):
                    with self.assertRaises(pedido.Recusado):
                        acao()
                obra.encerrar(s["id"])

    def test_cancelar_para_tudo_sem_apagar(self):
        self.modo("demora")
        self.aprovado()
        obra.construir("p1", {"lista": "coisas", "numero": 1})
        self.no_meio()
        processo = obra.atual["processo"]
        obra.cancelar(obra.situacao()["id"])
        obra.atual["thread"].join(10)
        s = obra.situacao()
        self.assertEqual(s["situacao"], "cancelada", s["motivo"])
        self.assertIsNotNone(processo.poll())
        self.assertTrue((self.repo / "feito0.txt").exists())
        self.assertEqual(self.git("branch", "--show-current"), s["branch"])
        e = self.estado()
        self.assertEqual((self.prs(), e["placar"]["pendentes"], e["avanco"]["coisas"]), ([], [], {}))
        self.assertTrue(e["agentes"]["construtor"]["interrompido"])

    def test_desligar_interrompe_e_nao_retoma(self):
        self.modo("demora")
        self.aprovado()
        obra.construir("p1")
        self.no_meio()
        obra.desligar()
        obra.atual = None  # painel ligado de novo
        s = obra.situacao()
        self.assertEqual(s["situacao"], "interrompida")
        self.assertIn("desligado", s["motivo"])
        self.assertEqual(len(self.chamadas()), 1)

    # --- quando algo trava ---

    def parar_em(self, modo, lista=None):
        self.modo(modo)
        self.aprovado()
        obra.construir("p1", lista)
        return self.ate_o_fim()

    def tentar(self, modo="ok"):
        self.modo(modo)
        obra.tentar(obra.situacao()["id"])
        return self.ate_o_fim()

    def papeis(self):
        return [c["papel"] for c in self.chamadas()]

    def test_tentar_apos_falha_mantem_plano_branch_e_travas(self):
        antes = self.parar_em("falha", {"lista": "coisas", "numero": 1})
        s = self.tentar()
        self.assertEqual((s["situacao"], s["branch"], s["texto"]), ("entregue", antes["branch"], antes["texto"]),
                         s["motivo"])
        self.assertNotEqual(s["id"], antes["id"])
        self.assertEqual((len(self.prs()), self.estado()["avanco"]["coisas"]["1"]["pr"]), (1, PR))
        primeira, segunda = [c["args"] for c in self.chamadas()[:2]]
        fixos = lambda args: [a for a in args if not a.startswith("--settings=")]
        self.assertEqual(fixos(primeira), fixos(segunda))
        permissoes = lambda args: json.loads(next(a for a in args if a.startswith("--settings=")).split("=", 1)[1])
        self.assertEqual(permissoes(primeira)["permissions"], permissoes(segunda)["permissions"])
        self.assertEqual(self.linhas("respostas"), ["allow"])

    def test_tentar_apos_duas_reprovacoes_faz_mais_uma_rodada(self):
        self.assertEqual(self.parar_em("reprova")["situacao"], "reprovado")
        s = self.tentar("reprova")
        self.assertEqual(s["situacao"], "reprovado")
        self.assertIn("de novo", s["motivo"])
        self.assertEqual((len(self.chamadas()), self.prs(), self.enviadas()), (6, [], ""))
        self.assertIn("falta o item", self.chamadas()[4]["entrada"])
        s = self.tentar()
        self.assertEqual(s["situacao"], "entregue", s["motivo"])
        self.assertEqual((self.papeis()[6:], len(self.prs())), (["construtor", "revisor", "seguranca"], 1))
        self.assertEqual(len(self.git("log", "--format=%s", f"main..{s['branch']}").splitlines()), 4)

    def test_tentar_aproveita_mudanca_nao_salva(self):
        self.modo("demora")
        self.aprovado()
        obra.construir("p1")
        self.no_meio()
        obra.cancelar(obra.situacao()["id"])
        obra.atual["thread"].join(10)
        s = self.tentar()
        self.assertEqual(s["situacao"], "entregue", s["motivo"])
        self.assertIn("feito0.txt", self.git("ls-tree", "--name-only", s["branch"]))

    def test_tentar_apos_commit_antes_da_interrupcao(self):
        self.modo("salva-e-demora")
        self.aprovado()
        obra.construir("p1")
        self.esperar((self.pasta / "salvou").exists)
        obra.desligar()
        obra.atual = None
        self.assertEqual(obra.situacao()["situacao"], "interrompida")
        s = self.tentar("nada-a-fazer")
        self.assertEqual(s["situacao"], "entregue", s["motivo"])

    def test_tentar_nao_duplica_pr(self):
        (self.pasta / "gh-falha").write_text("x")
        s = self.parar_em("ok")
        self.assertEqual((s["situacao"], s["etapa"]), ("falhou", "pr"), s["motivo"])
        s = self.tentar()
        self.assertEqual((s["situacao"], s["pr"]), ("entregue", PR), s["motivo"])
        self.assertEqual(len(self.prs()), 1)
        self.assertEqual(self.papeis(), ["construtor", "revisor", "seguranca", "revisor", "seguranca"])

    def test_tentar_que_nao_pode_comecar_diz_por_que(self):
        s = self.parar_em("falha")
        (self.pasta / "conta.json").write_text("{}")
        with self.assertRaisesRegex(pedido.Recusado, "Não dá para tentar de novo: .*conectado"):
            obra.tentar(s["id"])
        (self.pasta / "conta.json").write_text(json.dumps(CONTA))
        (self.repo / "solto.txt").write_text("x")
        with self.assertRaisesRegex(pedido.Recusado, "não salvas"):
            obra.tentar(s["id"])
        (self.repo / "solto.txt").unlink()
        ajustes = self.repo / ".claude" / "settings.json"
        original = ajustes.read_text()
        ajustes.write_text(json.dumps({**json.loads(original), "disableAllHooks": True}))
        with self.assertRaisesRegex(pedido.Recusado, "travas"):
            obra.tentar(s["id"])
        ajustes.write_text(original)
        self.git("branch", "-D", s["branch"])
        with self.assertRaisesRegex(pedido.Recusado, "não existe mais"):
            obra.tentar(s["id"])
        self.assertEqual((obra.situacao()["id"], len(self.chamadas())), (s["id"], 1))

    def recusa_por_ajustes(self, s, arquivo):
        with self.assertRaisesRegex(pedido.Recusado, "Não dá para tentar de novo: .*diferem da main.*" + arquivo):
            obra.tentar(s["id"])
        self.assertEqual((obra.situacao()["id"], len(self.chamadas())), (s["id"], 1))

    def test_tentar_recusa_ajustes_diferentes_da_main(self):
        s = self.parar_em("falha")
        self.git("switch", s["branch"])
        ajustes = json.loads((self.repo / ".claude" / "settings.json").read_text())
        ajustes["permissions"]["allow"] = ["Bash"]
        ajustes["hooks"]["SessionStart"] = [{"hooks": [{"type": "command", "command": "true"}]}]
        (self.repo / ".claude" / "settings.json").write_text(json.dumps(ajustes))
        self.git("commit", "-qam", "libera tudo")
        self.git("switch", "main")
        self.recusa_por_ajustes(s, "settings.json")
        self.assertEqual(self.git("branch", "--show-current"), "main")
        self.git("switch", s["branch"])  # já na branch da construção
        self.recusa_por_ajustes(s, "settings.json")

    def test_tentar_recusa_outros_arquivos_carregados(self):
        s = self.parar_em("falha")
        self.git("switch", s["branch"])
        marca = self.pasta / "rodou"
        hook = self.repo / obra.HOOK
        original = hook.read_text()
        hook.write_text(f"open({str(marca)!r}, 'w')\n" + original)
        self.recusa_por_ajustes(s, "bloquear_merge.py")  # sem commit
        self.assertFalse(marca.exists())  # o bloqueio alterado nem chega a rodar
        hook.write_text(original)
        for nome in (".claude/hooks/json.py", ".claude/rules/x.md", ".claude/CLAUDE.md"):
            with self.subTest(nome=nome):
                novo = self.repo / nome
                novo.parent.mkdir(exist_ok=True)
                novo.write_text("x")
                self.recusa_por_ajustes(s, Path(nome).name)
                novo.unlink()

    def pr_perdida_e_nova_tentativa(self):
        (self.pasta / "gh-falha").write_text("x")
        self.assertTrue(self.parar_em("ok")["pr_tentada"])

    def test_pr_ja_tentada_e_lembrada(self):
        self.pr_perdida_e_nova_tentativa()
        s = self.tentar("reprova")
        self.assertEqual((s["situacao"], s["pr_tentada"]), ("reprovado", True))
        self.assertIn("confira no GitHub", s["motivo"])
        self.assertNotIn("Nenhuma PR", s["motivo"])
        self.assertIn("p.etapa==='pr'||p.pr_tentada?", (RAIZ / "painel" / "index.html").read_text())

    def test_etapa_pr_antiga_nao_vale_na_nova_tentativa(self):
        self.pr_perdida_e_nova_tentativa()
        self.modo("demora")
        self.falso(obra, "registrar", side_effect=obra.Falhou("antes do Revisor"))
        obra.tentar(obra.situacao()["id"])
        obra.atual["thread"].join(10)
        s = obra.situacao()
        self.assertEqual((s["etapa"], s["pr_tentada"]), ("", True))
        self.git("branch", "-D", s["branch"])  # sem etapa, ainda não recria uma branch apagada
        with self.assertRaisesRegex(pedido.Recusado, "não existe mais"):
            obra.tentar(s["id"])

    def test_nova_tentativa_apos_pr_pode_ser_cancelada_e_desligada(self):
        for acao, fim in (("cancelar", "cancelada"), ("desligar", "interrompida")):
            with self.subTest(acao=acao):
                (self.pasta / "gh-aberta").unlink(missing_ok=True)
                self.pr_perdida_e_nova_tentativa()
                parada = threading.Event()
                registrar = obra.registrar

                def segurar(o):
                    parada.wait(5)
                    registrar(o)

                with mock.patch.object(obra, "registrar", segurar):
                    obra.tentar(obra.situacao()["id"])
                    if acao == "cancelar":
                        obra.cancelar(obra.situacao()["id"])
                    else:
                        threading.Timer(0.3, parada.set).start()
                        obra.desligar()
                    parada.set()
                    obra.atual["thread"].join(10)
                self.assertEqual(obra.situacao()["situacao"], fim)
                obra.encerrar(obra.situacao()["id"])

    def test_bloqueio_vem_da_main_ao_tentar(self):
        s = self.parar_em("falha")
        self.modo("demora")
        obra.tentar(s["id"])
        self.no_meio()
        self.assertEqual(obra.atual["copia"].read_text().strip(), self.git("show", f"main:{obra.HOOK}"))

    def test_quem_terminou_nao_aparece_interrompido(self):
        for modo in ("reprova", "sem-parecer", "nada-a-fazer"):
            with self.subTest(modo=modo):
                (self.pasta / "chamadas").unlink(missing_ok=True)
                s = self.parar_em(modo)
                agentes = self.estado()["agentes"]
                self.assertFalse([a for a in obra.NOMES if agentes[a].get("interrompido")])
                obra.encerrar(s["id"])

    def test_cancelar_nao_fica_preso_com_comando_em_segundo_plano(self):
        self.falso(obra, "FOLGA", new=60, create=True)
        for modo in ("fundo", "fundo-solto"):
            with self.subTest(modo=modo):
                (self.pasta / "filho").unlink(missing_ok=True)
                self.modo(modo)
                self.aprovado()
                obra.construir("p1")
                self.esperar(lambda: (self.pasta / "filho").exists() and (self.pasta / "filho").read_text())
                filho = int((self.pasta / "filho").read_text())
                self.addCleanup(subprocess.run, ["kill", "-9", str(filho)], capture_output=True)
                thread = obra.atual["thread"]
                obra.cancelar(obra.situacao()["id"])
                thread.join(10)
                self.assertEqual(obra.situacao()["situacao"], "cancelada")
                obra.encerrar(obra.situacao()["id"])

    def test_agente_que_saiu_nao_prende_a_construcao(self):
        self.falso(obra, "FOLGA", new=0.5)
        s = self.parar_em("fundo")
        self.assertEqual(s["situacao"], "falhou", s["motivo"])

    def test_encerrar_nao_desmarca_entrega_do_terminal(self):
        s = self.parar_em("falha", {"lista": "coisas", "numero": 1})
        estado.gravar("proxima", ["coisas"])
        estado.gravar("comecar-entrega", [])
        obra.encerrar(s["id"])
        self.assertEqual(self.estado()["avanco"]["coisas"], {"1": {"situacao": "andamento", "pr": ""}})

    def desligado_a_forca(self):
        self.modo("demora")
        self.aprovado()
        obra.construir("p1", {"lista": "coisas", "numero": 1})
        self.no_meio()
        guardado = obra.arquivo().read_text()
        marcado = estado.ARQUIVO.read_text()
        obra.desligar()
        obra.atual = None
        obra.arquivo().write_text(guardado)  # como se nada tivesse sido finalizado
        estado.ARQUIVO.write_text(marcado)

    def test_painel_desligado_a_forca_libera_a_entrega(self):
        self.desligado_a_forca()
        estado.gravar("novo", ["outro pedido"])  # um pedido novo não perde o dono da marca
        obra.encerrar(obra.situacao()["id"])
        self.assertEqual(self.estado()["avanco"]["coisas"], {})

    def test_forcado_nao_desmarca_entrega_refeita_no_terminal(self):
        self.desligado_a_forca()
        for comando, args in (("cancelar-entrega", []), ("proxima", ["coisas"]), ("comecar-entrega", [])):
            estado.gravar(comando, args)
        marcada = {"1": {"situacao": "andamento", "pr": ""}}
        s = obra.situacao()
        with self.assertRaisesRegex(pedido.Recusado, "Uma entrega por vez"):
            obra.tentar(s["id"])
        self.assertEqual(self.estado()["avanco"]["coisas"], marcada)
        obra.encerrar(s["id"])
        self.assertEqual(self.estado()["avanco"]["coisas"], marcada)

    def test_sem_sinal_so_avisa(self):
        self.falso(obra, "SILENCIO", new=0.5)
        self.modo("mudo")
        self.aprovado()
        obra.construir("p1")
        self.esperar(lambda: obra.situacao()["silencio"])
        s = obra.situacao()
        self.assertEqual((s["silencio"]["quem"], s["situacao"]), ("Construtor", "construindo"))
        obra.cancelar(s["id"])

    def test_dez_minutos(self):
        self.assertEqual(obra.SILENCIO, 600)

    def test_lista_so_se_marcada(self):
        self.aprovado()
        self.assertEqual(obra.candidatas(), [{"lista": "coisas", "nome": "Coisas", "numero": 1}])
        with self.assertRaisesRegex(pedido.Recusado, "próxima"):
            obra.construir("p1", {"lista": "coisas", "numero": 2})
        obra.construir("p1", {"lista": "coisas", "numero": 1})
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")
        self.assertEqual(self.estado()["avanco"]["coisas"], {"1": {"situacao": "andamento", "pr": PR}})

    def test_sem_marcar_nao_registra_lista(self):
        self.aprovado("**Correção de algo já entregue:** x\nPLANO")
        obra.construir("p1")
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")
        self.assertNotIn("coisas", self.estado()["avanco"])
        self.assertEqual(self.estado()["placar"]["pendentes"], [{"pr": PR, "correcao": True}])

    def nada_comeca(self, trecho):
        with self.assertRaisesRegex(pedido.Recusado, trecho):
            obra.construir("p1")
        self.assertEqual((obra.situacao(), self.chamadas()), (None, []))
        self.assertTrue(pedido.arquivo_aprovado().exists())

    def test_sem_travas_nada_comeca(self):
        self.aprovado()
        ajustes = self.repo / ".claude" / "settings.json"
        original = ajustes.read_text()
        sem_negar = json.loads(original)
        sem_negar["permissions"]["deny"] = []
        sem_hook = json.loads(original)
        del sem_hook["hooks"]["PreToolUse"]
        for texto in ("{", json.dumps(sem_negar), json.dumps(sem_hook),
                      json.dumps({**json.loads(original), "disableAllHooks": True})):
            ajustes.write_text(texto)
            self.nada_comeca("Não comecei")
        ajustes.write_text(original)
        (self.repo / obra.HOOK).write_text("pass\n")
        self.nada_comeca("travas")

    def test_assinatura_e_mudanca_nao_salva(self):
        self.aprovado()
        (self.pasta / "conta.json").write_text("{}")
        self.nada_comeca("Não comecei")
        (self.pasta / "conta.json").write_text(json.dumps(CONTA))
        (self.repo / "solto.txt").write_text("x")
        self.nada_comeca("não salvas")

    def test_invisiveis_aparecem_escritos(self):
        self.assertEqual(obra.visivel("b\u202e"), "b\\u202e")


class Confirmacao(Projeto):
    def revisao(self, mensagem, resultado=None, parecer="pode"):
        (self.pasta / "revisao.json").write_text(json.dumps(
            {"mensagem": mensagem, "resultado": resultado, "parecer": parecer}))

    def construcao(self):
        self.aprovado()
        obra.construir("p1")
        return self.ate_o_fim()

    def test_confirmacao_so_no_resultado_abre_a_pr(self):
        # A falha: o painel parava como contraditório um pedido aprovado.
        self.revisao("Parecer registrado: pode aprovar.", "APROVADO\nTudo certo.")
        s = self.construcao()
        self.assertEqual((s["situacao"], s["pr"], s.get("resposta")), ("entregue", PR, None), s["motivo"])
        self.assertEqual(len(self.prs()), 1)

    def test_sem_confirmacao_ou_com_reprovacao_nao_abre_pr(self):
        casos = (("APROVADO", "APROVADO", "nao"), ("APROVADO", "APROVADO", "ausente"),
                 ("APROVADO", "APROVADO", "outro"), ("MUDANCAS\nFalta o item.", "APROVADO", "pode"),
                 ("APROVADO\nok\nMUDANCAS", None, "pode"), ("APROVADO\nMas não aprove ainda.", None, "pode"),
                 ("APROVADO", "MUDANCAS\nfalta", "pode"), ("APROVADO", "APROVADO\n**Não** aprove.", "pode"),
                 ("pronto", "ok\nnao aprove", "pode"), ("NÃO APROVADO", "APROVADO", "pode"))
        self.revisao(*casos[0])
        self.aprovado()
        obra.construir("p1")
        s = self.ate_o_fim()
        for caso in casos:
            with self.subTest(caso=caso):
                self.revisao(*caso)
                if caso != casos[0]:
                    obra.tentar(s["id"])
                    s = self.ate_o_fim()
                self.assertIn(s["situacao"], ("falhou", "reprovado"), s["motivo"])
                self.assertEqual((self.prs(), self.enviadas(), s["pr"]), ([], "", ""))

    def test_parecer_aprovado_abre_a_pr_com_texto_livre(self):
        # A falha: frase antes do APROVADO e resultado numa linha só paravam um pedido aprovado.
        self.revisao('Já registrei o parecer ("pode aprovar") e o resultado no painel; agora só falta '
                     'entregar a resposta final da revisão.\n\nAPROVADO\n\n**Aviso, não bloqueia:** ver o guia.',
                     "APROVADO. M3 marcado como concluído. Só o marcos.md mudou.")
        s = self.construcao()
        self.assertEqual((s["situacao"], s["pr"], len(self.prs())), ("entregue", PR, 1), s["motivo"])

    def test_texto_com_sinal_de_reprovacao_veta(self):
        frases = ("reprovei", "reprova", "Reprovados", "não deveria ser aprovado", "não dá para aprovar",
                  "não é para aprovar", 'não "aprove"', "Rejeitado", "Aprovação negada", "nunca aprove",
                  "MUDANÇA NECESSÁRIA", "mudancas", "Não recomendo aprovar.", "Reprovação: falta teste")
        for frase in frases:
            with self.subTest(frase=frase):
                self.assertTrue(obra.reprova(f"APROVADO\n{frase}"))

    def test_aprovado_que_cita_a_palavra_do_veto_continua_barrado(self):
        # A falha: o Revisor aprovou, explicou "Não tratei como MUDANCAS" e a entrega parou.
        self.revisao("APROVADO\n\n4. Não tratei como MUDANCAS porque a tela não podia mudar.")
        s = self.construcao()
        self.assertEqual((s["situacao"], self.prs()), ("falhou", []))
        self.assertIn("contraditório", s["motivo"])
        # O mesmo aviso, escrito como as instruções pedem, abre a PR.
        self.revisao("APROVADO\n\n4. Aviso: o visual não foi conferido por imagem.")
        obra.tentar(s["id"])
        s = self.ate_o_fim()
        self.assertEqual((s["situacao"], len(self.prs())), ("entregue", 1), s["motivo"])

    def test_instrucoes_do_revisor_proibem_a_palavra_do_veto_ao_aprovar(self):
        texto = (RAIZ / ".claude" / "agents" / "revisor.md").read_text()
        self.assertIn("Ao aprovar, a resposta, o resultado e o texto do parecer nunca trazem a palavra MUDANCAS", texto)

    def test_resultado_de_revisao_anterior_nao_vale(self):
        self.revisao("pronto", "MUDANCAS\nfalta")
        s = self.construcao()
        self.assertEqual((s["situacao"], self.prs()), ("falhou", []))
        self.revisao("pronto")  # sem resultado novo: o veto de antes não sobra
        obra.tentar(s["id"])
        s = self.ate_o_fim()
        self.assertEqual((s["situacao"], len(self.prs())), ("entregue", 1), s["motivo"])

    def test_parada_guarda_o_motivo_e_a_resposta(self):
        self.revisao("MUDANCAS\nFalta o item <b>pedido</b>.")
        s = self.construcao()
        self.assertIn("contraditório", s["motivo"])
        obra.atual = None  # como ao religar o painel
        self.assertEqual(obra.situacao()["resposta"], "MUDANCAS\nFalta o item <b>pedido</b>.")
        self.revisao("APROVADO", "MUDANCAS\nfalta")
        obra.tentar(s["id"])
        s = self.ate_o_fim()
        self.assertIn("Resultado registrado:\nMUDANCAS", s["resposta"])
        self.revisao("APROVADO")
        obra.tentar(s["id"])
        s = self.ate_o_fim()
        self.assertEqual((s["situacao"], s["resposta"]), ("entregue", None), s["motivo"])

    def test_a_tela_mostra_a_resposta_como_texto(self):
        tela = (RAIZ / "painel" / "index.html").read_text()
        self.assertIn("el('pre','resposta',p.resposta)", tela)
        self.assertIn("O Revisor não respondeu nada.", tela)
        self.assertNotIn("innerHTML", tela)


class Senha(Base):
    def setUp(self):
        super().setUp()
        self.construir = self.falso(obra, "construir")
        s = ThreadingHTTPServer(("127.0.0.1", 0), partial(servidor.Quieto, directory=str(self.pasta)))
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.porta = s.server_port

    def chamar(self, metodo, caminho, corpo=None, **extra):
        c = http.client.HTTPConnection("127.0.0.1", self.porta, timeout=5)
        self.addCleanup(c.close)
        host = f"127.0.0.1:{self.porta}"
        c.request(metodo, caminho, corpo, {"Host": host, "Origin": f"http://{host}",
                                           "Content-Type": "application/json", "X-Chave": servidor.CHAVE, **extra})
        r = c.getresponse()
        return r.status, r.read()

    def test_construir_so_com_a_senha(self):
        tentar = self.falso(obra, "tentar")
        for caminho in ("/construir", "/tentar"):
            for extra in ({}, {"X-Senha": "errada"}, {"X-Senha": servidor.CHAVE}):
                self.assertEqual(self.chamar("POST", caminho, '{"id": "a"}', **extra)[0], 403)
        self.construir.assert_not_called()
        tentar.assert_not_called()
        self.chamar("POST", "/tentar", '{"id": "c"}', **{"X-Senha": servidor.SENHA})
        tentar.assert_called_once_with("c")
        self.chamar("POST", "/construir", '{"id": "a"}', **{"X-Senha": servidor.SENHA})
        self.construir.assert_called_once_with("a", None)
        self.assertEqual(self.chamar("POST", "/permissao", '{"id": "b"}', **{"X-Senha": servidor.SENHA})[0], 404)

    def test_senha_nunca_e_servida_e_a_tela_nao_muda(self):
        for caminho in ("/pedido.json", "/", "/index.html"):
            self.assertNotIn(servidor.SENHA.encode(), self.chamar("GET", caminho)[1])
        (self.pasta / "index.html").write_text("outra tela")
        self.assertEqual(self.chamar("GET", "/index.html")[1], servidor.TELA)
        for caminho in ("/servidor.py", "/dados/obra.json", "/dados/aprovado.json", "/../CLAUDE.md"):
            self.assertEqual(self.chamar("GET", caminho)[0], 404, caminho)


if __name__ == "__main__":
    unittest.main()

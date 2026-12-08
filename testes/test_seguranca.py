"""A conferência de segurança, no painel e no /build. Claude e gh são falsos e o projeto é uma cópia
temporária. Os "segredos" daqui são inventados."""
import json, sys, unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
sys.path.insert(0, str(RAIZ / "testes"))
import conferencia, estado, obra, pedido, rotina
import test_obra
from test_decisoes import LISTA

RISCOS = ("segredo", "trava", "comando", "fora")


class NoPainel(test_obra.Projeto):
    def seguranca(self, caso):
        (self.pasta / "seguranca").write_text(caso)

    def construcao(self, caso):
        self.seguranca(caso)
        self.aprovado()
        obra.construir("p1")
        return self.ate_o_fim()

    def nada_saiu(self, s):
        self.assertEqual(s["situacao"], "bloqueado", s["motivo"])
        self.assertEqual((self.prs(), self.enviadas(), s["pr"], self.estado()["placar"]["pendentes"]), ([], "", "", []))
        self.assertEqual(self.estado()["aguardando"], obra.VEZ_DO_BLOQUEIO)
        # O que o agente escreveu não chega à tela nem ao que fica guardado.
        for texto in (json.dumps(s), estado.ARQUIVO.read_text(), obra.arquivo().read_text()):
            self.assertNotIn("SEGREDO-123", texto)
        self.assertFalse(estado.arquivo_conferido().exists())

    def test_os_quatro_riscos_nao_abrem_pr(self):
        for caso in RISCOS:
            with self.subTest(caso=caso):
                s = self.construcao(caso)
                self.nada_saiu(s)
                self.assertEqual((s["etapa"], s["seguranca"]["situacao"]), ("seguranca", "bloqueado"))
                achado = s["seguranca"]["achados"][0]
                self.assertEqual(achado["motivo"], conferencia.RISCOS[caso][0])
                self.assertTrue(achado["onde"].startswith("feito"), achado)
                self.assertIn(achado["motivo"], self.estado()["agentes"]["seguranca"]["resultado"])
                obra.encerrar(s["id"])

    def test_conferencia_que_falha_ou_mudanca_depois_nao_abrem_pr(self):
        for caso, situacao in (("falha", "incompleta"), ("lixo", "incompleta"), ("muda", "mudou")):
            with self.subTest(caso=caso):
                s = self.construcao(caso)
                self.nada_saiu(s)
                self.assertEqual(s["seguranca"]["situacao"], situacao)
                obra.encerrar(s["id"])

    def test_mudanca_entre_a_conferencia_e_o_envio(self):
        original = obra.conferir_seguranca

        def e_depois_muda(o, commit):
            original(o, commit)
            (self.repo / "solto.txt").write_text("x")

        self.falso(obra, "conferir_seguranca", new=e_depois_muda)
        s = self.construcao("ok")
        self.nada_saiu(s)
        self.assertEqual(s["seguranca"]["situacao"], "mudou")

    def test_limpa_abre_e_o_agente_so_le(self):
        s = self.construcao("permissao")
        self.assertEqual((s["situacao"], s["pr"], len(self.prs())), ("entregue", PR, 1), s["motivo"])
        self.assertEqual([c["papel"] for c in self.chamadas()], ["construtor", "revisor", "seguranca"])
        args = self.chamadas()[2]["args"]
        self.assertIn("--tools=Read,Glob,Grep", args)
        self.assertEqual(self.linhas("respostas"), ["allow", "deny"])  # o pedido dela nem é perguntado
        self.assertIn("feito0.txt", (self.pasta / "material").read_text())
        self.assertEqual(self.estado()["seguranca"]["situacao"], "liberado")

    def test_aviso_deixa_abrir_e_aparece(self):
        s = self.construcao("aviso")
        self.assertEqual((s["situacao"], len(self.prs())), ("entregue", 1), s["motivo"])
        self.assertEqual(s["seguranca"]["achados"], [{"risco": "trava", "motivo": conferencia.RISCOS["trava"][1],
                                                      "onde": conferencia.SEM_LUGAR}])
        self.assertIn("avisos de segurança", " ".join(json.loads(self.prs()[0])))

    def test_tentar_de_novo_corrige_revisa_e_confere(self):
        s = self.construcao("segredo")
        self.assertEqual(len(self.chamadas()), 3)  # nenhuma correção automática
        self.seguranca("ok")
        obra.tentar(s["id"])
        s = self.ate_o_fim()
        self.assertEqual((s["situacao"], len(self.prs())), ("entregue", 1), s["motivo"])
        self.assertEqual([c["papel"] for c in self.chamadas()[3:]], ["construtor", "revisor", "seguranca"])
        self.assertIn("A Segurança bloqueou", self.chamadas()[3]["entrada"])
        # O commit barrado não vai junto no histórico enviado.
        self.assertEqual(len(self.git("log", "--format=%h", f"main..{s['branch']}").splitlines()), 1)

    def test_correcao_salva_nao_e_desfeita_se_o_revisor_falhar(self):
        s = self.construcao("segredo")
        self.seguranca("ok")
        revisao = self.pasta / "revisao.json"
        revisao.write_text(json.dumps({"parecer": "ausente", "mensagem": "?", "resultado": None}))
        obra.tentar(s["id"])
        s = self.ate_o_fim()
        self.assertEqual(s["situacao"], "falhou", s["motivo"])
        corrigido = self.git("rev-parse", s["branch"])
        revisao.unlink()
        obra.tentar(s["id"])
        s = self.ate_o_fim()
        self.assertEqual((s["situacao"], len(self.prs())), ("entregue", 1), s["motivo"])
        self.assertEqual(self.git("rev-parse", s["branch"]), corrigido)
        self.assertFalse(s["nao_desfeito"])

    def test_branch_ja_enviada_nao_promete_que_desfez(self):
        s = self.construcao("segredo")
        self.git("push", "-q", "origin", s["branch"])
        barrado = self.git("rev-parse", s["branch"])
        self.seguranca("ok")
        obra.tentar(s["id"])
        s = self.ate_o_fim()
        self.assertTrue(s["nao_desfeito"], s["motivo"])
        self.assertIn("NÃO foram desfeitos", self.chamadas()[3]["entrada"])
        self.git("merge-base", "--is-ancestor", barrado, s["branch"])

    def test_tentar_apos_incompleta_so_revisa_e_confere(self):
        s = self.construcao("falha")
        self.seguranca("ok")
        obra.tentar(s["id"])
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")
        self.assertEqual([c["papel"] for c in self.chamadas()[3:]], ["revisor", "seguranca"])

    def test_guardar_lista_tambem_confere(self):
        self.seguranca("segredo")
        (self.pasta / "plano").write_text(LISTA)
        pedido.pedir("uma ideia grande")
        self.esperar(lambda: pedido.situacao()["situacao"] == "pronto")
        obra.guardar_texto(pedido.situacao()["id"], "lista")
        s = self.ate_o_fim()
        self.nada_saiu(s)
        self.seguranca("ok")
        obra.tentar(s["id"])
        s = self.ate_o_fim()
        self.assertEqual((s["situacao"], len(self.prs())), ("entregue", 1), s["motivo"])


PR = test_obra.PR


class NoBuild(test_obra.Projeto):
    """Os mesmos comandos que o /build roda: preparar, registrar e a rotina que envia e abre a PR."""

    def setUp(self):
        super().setUp()
        self.falso(rotina, "RAIZ", new=self.repo)
        self.rodar = self.falso(rotina, "rodar")
        self.git("switch", "-qc", "pandorinha/x")
        self.salvar("novo.txt")

    def salvar(self, nome, texto="x\n"):
        (self.repo / nome).write_text(texto)
        self.git("add", "-A")
        self.git("commit", "-qm", nome)

    def preparar(self):
        estado.gravar("seguranca", ["preparar"])
        return self.estado()["seguranca"]

    def conferir(self, veredito, risco="", codigo=None):
        r = self.preparar()
        texto = f"SEGURANCA: {veredito}\nCodigo: {codigo or r['codigo']}"
        if risco:
            texto += f"\nRisco: {risco}\nOnde: novo.txt"
        estado.gravar("seguranca", ["registrar", texto])
        return self.estado()["seguranca"]

    def recusa_a_pr(self, situacao):
        with self.assertRaises(SystemExit):
            rotina.main(["pr", "título", "texto"])
        self.rodar.assert_not_called()
        self.assertEqual(self.estado()["seguranca"]["situacao"], situacao)

    def test_sem_conferencia_nao_abre(self):
        self.recusa_a_pr("incompleta")
        self.preparar()
        self.recusa_a_pr("incompleta")

    def test_os_quatro_riscos(self):
        for risco in RISCOS:
            with self.subTest(risco=risco):
                s = self.conferir("BLOQUEADO", risco)
                self.assertEqual(s["achados"], [{"risco": risco, "motivo": conferencia.RISCOS[risco][0],
                                                 "onde": "novo.txt"}])
                self.recusa_a_pr("bloqueado")
                resultado = self.estado()["agentes"]["seguranca"]["resultado"]
                self.assertIn("PR NÃO ABERTA", resultado)
                self.assertIn("Onde: novo.txt", resultado)

    def test_conferencia_incompleta(self):
        for veredito, codigo in (("INCOMPLETA", None), ("talvez", None), ("LIBERADO", "outro")):
            with self.subTest(veredito=veredito, codigo=codigo):
                self.conferir(veredito, codigo=codigo)
                self.recusa_a_pr("incompleta")
        self.salvar("imagem.bin", "\0\1\2")
        self.assertEqual(self.preparar()["situacao"], "incompleta")
        self.recusa_a_pr("incompleta")

    def test_mudanca_depois(self):
        self.conferir("LIBERADO")
        (self.repo / "novo.txt").write_text("sem salvar")
        self.recusa_a_pr("mudou")
        self.git("checkout", "novo.txt")
        self.conferir("LIBERADO")
        self.salvar("outro.txt")
        self.recusa_a_pr("mudou")

    def test_limpa_ou_com_aviso_envia_e_abre(self):
        for veredito, risco in (("LIBERADO", ""), ("AVISO", "trava")):
            with self.subTest(veredito=veredito):
                self.rodar.reset_mock()
                self.conferir(veredito, risco)
                rotina.main(["pr", "título", "texto"])
                self.assertEqual([c.args[:2] for c in self.rodar.call_args_list], [("git", "push"), ("gh", "pr")])

    def test_segredo_bloqueia_mesmo_como_aviso(self):
        self.assertEqual(self.conferir("AVISO", "segredo")["situacao"], "bloqueado")

    def test_material_mostra_o_que_um_commit_removeu(self):
        self.salvar("novo.txt", "SEGREDO-123\n" + "a" * 5000 + "FINAL\n")
        self.salvar("novo.txt", "limpo\n")
        self.preparar()
        material = estado.arquivo_conferido().read_text()
        self.assertIn("+SEGREDO-123", material)
        self.assertIn("FINAL", material)
        self.assertLessEqual(max(map(len, material.splitlines())), conferencia.LINHA)

    def test_refazer_mantem_arquivos_e_so_apos_bloqueio(self):
        antes = self.git("rev-parse", "HEAD")
        estado.gravar("seguranca", ["refazer"])
        self.assertEqual(self.git("rev-parse", "HEAD"), antes)
        self.conferir("BLOQUEADO", "segredo")
        estado.gravar("seguranca", ["refazer"])
        self.assertEqual(self.git("rev-parse", "HEAD"), self.git("rev-parse", "main"))
        self.assertTrue((self.repo / "novo.txt").exists())
        self.salvar("corrigido.txt")
        corrigido = self.git("rev-parse", "HEAD")
        estado.gravar("seguranca", ["refazer"])  # o mesmo bloqueio não desfaz a correção
        self.assertEqual(self.git("rev-parse", "HEAD"), corrigido)

    def test_nova_revisao_apaga_a_conferencia(self):
        self.conferir("LIBERADO")
        estado.gravar("limpar-parecer", [])
        self.assertNotIn("seguranca", self.estado())
        self.recusa_a_pr("incompleta")


class Pecas(unittest.TestCase):
    def test_agente_so_tem_ferramentas_de_leitura(self):
        a = obra.instrucoes("seguranca", (RAIZ / ".claude" / "agents" / "seguranca.md").read_text())
        self.assertEqual(a["ferramentas"], "Read,Glob,Grep")

    def test_andamento_antigo_ganha_o_agente(self):
        e = estado.vazio()
        del e["agentes"]["seguranca"]
        self.assertIn("seguranca", estado.semear(e)["agentes"])

    def test_fluxo_e_tela(self):
        fluxo = (RAIZ / ".claude" / "skills" / "build" / "SKILL.md").read_text()
        for trecho in ("seguranca preparar", "seguranca registrar", "inclusive a de lista ou ideia",
                       "tentar de novo ou cancelar"):
            self.assertIn(trecho, fluxo)
        tela = (RAIZ / "painel" / "index.html").read_text()
        for trecho in ("PR NÃO ABERTA: problema de segurança", "'Segurança '+seguranca", "'Onde: '+a.onde",
                       "'Encerrar':'Cancelar'",
                       "p.nao_desfeito"):
            self.assertIn(trecho, tela)
        self.assertNotIn("innerHTML", tela)


if __name__ == "__main__":
    unittest.main()

"""Desfazer uma entrega.Claude, gh e GitHub são falsos e o projeto é uma cópia temporária:
nenhum merge real acontece."""
import subprocess, sys, unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
sys.path.insert(0, str(RAIZ / "testes"))
import ciclo, estado, ideias, obra, pedido, servidor
from test_obra import PR, Projeto


class Desfazer(Projeto):
    def setUp(self):
        super().setUp()
        self.merge = ("OPEN", "")
        self.falso(estado, "merge_da_pr", new=lambda pr: self.merge)
        self.falso(ciclo, "PAUSA", new=0)
        self.falso(ciclo, "conferir_codigo")
        self.falso(ciclo, "memo", new={"id": "", "fase": "esperando", "motivo": ""})
        self.falso(ciclo, "ao_religar")

    def no_github(self, numero, branch, titulo):
        """Faz o papel do merge da pessoa."""
        fora = self.pasta / f"github-{numero}"
        subprocess.run(["git", "clone", "-q", str(self.pasta / "origem"), str(fora)], check=True)
        for args in (["merge", "-q", "--no-ff", "-m", f"Merge pull request #{numero} from dono/{branch}",
                      "-m", titulo, f"origin/{branch}"], ["push", "-q", "origin", "main"]):
            subprocess.run(["git", *args], cwd=fora, check=True, capture_output=True)

    def entrega(self, numero=99, arquivo="novo.txt", texto="novo\n"):
        """Uma entrega feita por fora, já com o merge e a main local em dia."""
        branch = f"pandorinha/entrega-{numero}"
        self.git("switch", "-qc", branch)
        (self.repo / arquivo).parent.mkdir(exist_ok=True)
        (self.repo / arquivo).write_text(texto)
        for args in (["add", "-A"], ["commit", "-qm", "entrega"], ["push", "-qu", "origin", branch],
                     ["switch", "-q", "main"]):
            self.git(*args)
        self.no_github(numero, branch, f"Entrega {numero}")
        self.git("pull", "-q", "--ff-only")

    def branches_da_volta(self):
        return self.git("branch", "--list", "pandorinha/desfazer-*")

    def test_da_confirmacao_ao_merge(self):
        self.entrega()
        estado.gravar("liberar", [])
        e = self.estado()
        e["avanco"] = {"coisas": {"1": {"situacao": "feita", "pr": PR}}}
        estado.ARQUIVO.write_text(__import__("json").dumps(e))
        antes = self.git("rev-parse", "origin/main")

        obra.desfazer(99)
        s = self.ate_o_fim()
        self.assertEqual((s["situacao"], s["tipo"], s["pr"]), ("entregue", "desfazer", PR), s["motivo"])
        self.assertEqual([c["papel"] for c in self.chamadas()], ["revisor", "seguranca"])
        self.assertEqual(self.git("diff", "--name-status", f"main..{s['branch']}"), "D\tnovo.txt")
        self.assertEqual(self.git("rev-parse", "origin/main"), antes)  # nada muda sem o merge
        self.assertEqual(self.estado()["placar"]["pendentes"], [])
        self.assertIn("parecer", obra.conversa.ler()["mensagens"][-1])

        self.no_github(100, s["branch"], s["pedido"])
        self.merge = ("MERGED", "2026-01-15T12:00:00Z")
        ciclo.passo()
        self.assertFalse((self.repo / "novo.txt").exists())
        self.assertEqual([(x["numero"], x["desfeita"]["pr"]) for x in ideias.construidos()], [(99, 100)])
        e = self.estado()
        self.assertEqual((e["avanco"]["coisas"], e["placar"]["seguidos"], e["placar"]["contadas"]), ({}, 0, []))
        lista = servidor.listas_com_avanco()[0]
        self.assertEqual((lista["entregas"][0]["situacao"], lista["concluida"]), ("proxima", False))
        ciclo.ao_ligar()
        obra.atual = None
        with self.assertRaisesRegex(pedido.Recusado, "já foi desfeita"):
            obra.desfazer(99)

    def test_pr_fechada_mantem_a_entrega(self):
        self.entrega()
        obra.desfazer(99)
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")
        self.merge = ("CLOSED", "")
        ciclo.passo()
        self.assertIsNone(ideias.construidos()[0]["desfeita"])

    def test_entrega_antiga_sai_e_as_posteriores_ficam(self):
        self.entrega(98, "a.txt")
        self.entrega(99, "b.txt")
        obra.desfazer(98)
        s = self.ate_o_fim()
        self.assertEqual(s["situacao"], "entregue", s["motivo"])
        self.assertEqual(self.git("diff", "--name-status", f"main..{s['branch']}"), "D\ta.txt")
        self.no_github(100, s["branch"], s["pedido"])
        self.git("pull", "-q", "--ff-only")
        self.assertEqual([(x["numero"], bool(x["desfeita"])) for x in ideias.construidos()],
                         [(99, False), (98, True)])

    def test_fora_de_construidos_nao_comeca(self):
        self.entrega()
        with self.assertRaisesRegex(pedido.Recusado, "não está em Construídos"):
            obra.desfazer(7)
        self.assertEqual((obra.situacao(), self.branches_da_volta()), (None, ""))

    def backlog(self, antes, da_entrega, depois):
        """O marcos.md antes da entrega 98, com ela e com o que entrou depois."""
        self.entrega(97, "marcos.md", antes)
        self.entrega(98, "marcos.md", da_entrega)
        self.entrega(99, "marcos.md", depois)

    def marcos_da_volta(self):
        obra.desfazer(98)
        s = self.ate_o_fim()
        self.assertEqual(s["situacao"], "entregue", s["motivo"])
        self.assertEqual(self.git("diff", "--name-only", f"main..{s['branch']}"), "marcos.md")
        return self.git("show", f"{s['branch']}:marcos.md")

    def test_marcar_outros_itens_nao_impede(self):
        self.backlog("## Ideias\n\n- [ ] um\n- [ ] dois\n", "## Ideias\n\n- [x] um\n- [ ] dois\n",
                     "## Ideias\n\n- [x] um\n- [x] dois\n- [ ] três\n")
        self.assertEqual(self.marcos_da_volta(), "## Ideias\n\n- [ ] um\n- [x] dois\n- [ ] três")

    def test_marca_alheia_nao_impede_entrega_que_mudou_mais_que_marcas(self):
        self.backlog("texto\n\n## Ideias\n\n- [ ] um\n- [ ] dois\n",
                     "texto novo\n\n## Ideias\n\n- [x] um\n- [ ] dois\n",
                     "texto novo\n\n## Ideias\n\n- [x] um\n- [x] dois\n")
        self.assertEqual(self.marcos_da_volta(), "texto\n\n## Ideias\n\n- [ ] um\n- [x] dois")

    def test_item_reescrito_depois_e_conflito(self):
        self.backlog("## Ideias\n\n- [ ] um\n", "## Ideias\n\n- [x] um\n", "## Ideias\n\n- [x] outro nome\n")
        with self.assertRaisesRegex(pedido.Recusado, "mesmos trechos.*marcos.md"):
            obra.desfazer(98)
        self.assertEqual((obra.situacao(), self.branches_da_volta(), self.git("status", "--porcelain"),
                          self.git("branch", "--show-current")), (None, "", "", "main"))

    def test_conflito_explica_e_nao_cria_nada(self):
        self.entrega()
        (self.repo / "novo.txt").write_text("mudado depois\n")
        for args in (["commit", "-qam", "depois"], ["push", "-q", "origin", "main"]):
            self.git(*args)
        with self.assertRaisesRegex(pedido.Recusado, "mesmos trechos.*novo.txt"):
            obra.desfazer(99)
        self.assertEqual((obra.situacao(), self.branches_da_volta(), self.git("status", "--porcelain"),
                          self.git("branch", "--show-current"), self.chamadas()), (None, "", "", "main", []))

    def test_volta_que_muda_as_travas_nao_comeca(self):
        self.entrega(arquivo=".claude/rules/regra.md")
        with self.assertRaisesRegex(pedido.Recusado, "ajustes do projeto"):
            obra.desfazer(99)
        self.assertEqual((obra.situacao(), self.branches_da_volta(), self.git("branch", "--show-current")),
                         (None, "", "main"))

    def test_revisao_ou_seguranca_barram_sem_pr(self):
        for caso, situacao in (("revisao", "reprovado"), ("seguranca", "bloqueado")):
            with self.subTest(caso=caso):
                self.entrega(99 if caso == "revisao" else 101, f"{caso}.txt")
                self.modo("reprova" if caso == "revisao" else "ok")
                if caso == "seguranca":
                    (self.pasta / "seguranca").write_text("trava")
                obra.desfazer(99 if caso == "revisao" else 101)
                s = self.ate_o_fim()
                self.assertEqual((s["situacao"], self.prs()), (situacao, []), s["motivo"])
                self.assertNotIn("construtor", [c["papel"] for c in self.chamadas()])
                with self.assertRaisesRegex(pedido.Recusado, "tentada de novo"):
                    obra.tentar(s["id"])
                obra.encerrar(s["id"])
                obra.atual = None

    def test_pede_a_senha(self):
        self.assertIn("/desfazer", servidor.COM_SENHA)


if __name__ == "__main__":
    unittest.main()

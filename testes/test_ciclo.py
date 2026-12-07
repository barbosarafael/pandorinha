"""Depois do merge: o painel percebe, atualiza e religa. Claude, gh e GitHub são falsos e o projeto
é uma cópia temporária: nenhum merge real acontece."""
import json, os, subprocess, sys, unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
sys.path.insert(0, str(RAIZ / "testes"))
import ciclo, estado, obra, pedido, servidor
from test_obra import PR, Projeto


class Ciclo(Projeto):
    def setUp(self):
        super().setUp()
        self.merge = ("OPEN", "")
        self.falso(estado, "merge_da_pr", new=lambda pr: self.merge)
        self.falso(ciclo, "PAUSA", new=0)
        self.falso(ciclo, "conferir_codigo")
        self.falso(ciclo, "memo", new={"id": "", "fase": "esperando", "motivo": ""})
        self.religar = self.falso(ciclo, "ao_religar")

    def entregar(self, lista=None):
        self.aprovado()
        obra.construir("p1", lista)
        s = self.ate_o_fim()
        self.assertEqual(s["situacao"], "entregue", s["motivo"])
        return s

    def mergear(self, versao):
        """Faz o papel do merge no GitHub: a main de lá avança com a branch e um arquivo novo."""
        outro = self.pasta / f"github-{versao}"
        subprocess.run(["git", "clone", "-q", str(self.pasta / "origem"), str(outro)], check=True)
        subprocess.run(["git", "merge", "-q", "--no-ff", "-m", "merge", f"origin/{obra.situacao()['branch']}"],
                       cwd=outro, check=True, capture_output=True)
        (outro / versao).write_text("x")
        for args in (["add", "-A"], ["commit", "-qm", versao], ["push", "-q", "origin", "main"]):
            subprocess.run(["git", *args], cwd=outro, check=True, capture_output=True)
        self.merge = ("MERGED", "2026-01-15T12:00:00Z")

    def fase(self):
        return ciclo.visao(obra.situacao())["fase"]

    def nada_contado(self):
        e = self.estado()
        self.assertEqual((e["placar"]["seguidos"], e["placar"]["contadas"]), (0, []))
        self.religar.assert_not_called()

    def test_dois_pedidos_seguidos_ate_o_merge(self):
        for numero, versao in enumerate(("versao-1", "versao-2"), 1):
            self.entregar({"lista": "coisas", "numero": numero})
            ciclo.passo()
            self.assertEqual(self.fase(), "esperando")
            self.mergear(versao)
            ciclo.passo()
            self.assertEqual(self.fase(), "atualizando")
            # Já com a versão nova na pasta, antes de religar.
            self.assertTrue((self.repo / versao).exists())
            self.assertEqual(self.git("branch", "--show-current"), "main")
            e = self.estado()
            self.assertEqual((e["avanco"]["coisas"][str(numero)]["situacao"], e["aguardando"]), ("feita", ""))
            ciclo.passo()  # esperando religar: não repete nada
            self.assertEqual(self.religar.call_count, numero)
            ciclo.ao_ligar()  # o painel novo
            obra.atual = None
            self.assertEqual((obra.situacao(), ciclo.no_ar()), (None, PR))
            ciclo.esquecer()
            self.assertEqual(ciclo.no_ar(), "")
            self.merge = ("OPEN", "")
            # O gh falso repete o mesmo endereço; no GitHub cada pedido tem a sua PR.
            e["placar"]["contadas"] = []
            estado.ARQUIVO.write_text(json.dumps(e))
            self.git("push", "-q", "origin", "--delete", self.git("branch", "-r", "--list", "origin/pandorinha/*")
                     .split()[0].removeprefix("origin/"))
        self.assertEqual(self.estado()["placar"]["seguidos"], 2)

    def test_pr_aberta_ou_sem_internet_nao_conta(self):
        s = self.entregar()
        for merge, fase in ((("OPEN", ""), "esperando"), (None, "sem_conferir")):
            with self.subTest(fase=fase):
                self.merge = merge
                ciclo.passo()
                self.assertEqual((self.fase(), obra.situacao()["id"]), (fase, s["id"]))
                self.nada_contado()
                self.assertEqual(len(self.estado()["placar"]["pendentes"]), 1)

    def test_fechada_sem_merge_avisa_sem_contar(self):
        self.entregar({"lista": "coisas", "numero": 1})
        self.merge = ("CLOSED", "")
        ciclo.passo()
        self.assertEqual(self.fase(), "fechada")
        self.nada_contado()
        e = self.estado()
        self.assertEqual((e["placar"]["pendentes"], e["avanco"]["coisas"], e["aguardando"]), ([], {}, ""))
        obra.encerrar(obra.situacao()["id"])
        self.assertEqual((obra.situacao(), ciclo.no_ar()), (None, ""))

    def test_mudanca_nao_salva_mostra_o_motivo_e_deixa_tentar(self):
        s = self.entregar()
        self.mergear("versao-1")
        solto = self.repo / "solto.txt"
        solto.write_text("meu trabalho")
        ciclo.passo()
        self.assertEqual(self.fase(), "falhou")
        self.assertIn("não salvas", ciclo.visao(s)["motivo"])
        self.assertEqual((solto.read_text(), (self.repo / "versao-1").exists()), ("meu trabalho", False))
        self.religar.assert_not_called()
        ciclo.passo()  # não insiste sozinho
        self.assertEqual(self.fase(), "falhou")
        with self.assertRaises(pedido.Recusado):
            ciclo.tentar("outro")
        solto.unlink()
        ciclo.tentar(s["id"])
        self.esperar(lambda: self.religar.called)
        self.assertTrue((self.repo / "versao-1").exists())
        self.assertEqual(self.estado()["placar"]["seguidos"], 1)

    def test_falha_ao_baixar_ou_versao_quebrada_nao_religa(self):
        s = self.entregar()
        self.mergear("versao-1")
        origem = self.git("remote", "get-url", "origin")
        self.git("remote", "set-url", "origin", str(self.pasta / "sumiu"))
        ciclo.passo()
        self.assertEqual(self.fase(), "falhou")
        self.assertIn("git pull", ciclo.visao(s)["motivo"])
        self.git("remote", "set-url", "origin", origem)
        ciclo.conferir_codigo.side_effect = obra.Falhou("a versão nova do painel não liga")
        ciclo.tentar(s["id"])
        self.esperar(lambda: self.fase() == "falhou")
        self.assertIn("não liga", ciclo.visao(s)["motivo"])
        self.religar.assert_not_called()
        self.assertEqual((obra.situacao()["id"], ciclo.no_ar()), (s["id"], ""))

    def test_lista_guardada_atualiza_sem_mexer_no_placar(self):
        (self.pasta / "plano").write_text("**Ideia grande:** muito.\n1. a\n2. b")
        pedido.pedir("ideia grande")
        self.addCleanup(pedido.encerrar)
        self.esperar(lambda: pedido.situacao()["situacao"] == "pronto")
        obra.guardar_texto(pedido.situacao()["id"], "lista")
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")
        self.mergear("versao-1")
        ciclo.passo()
        self.assertTrue((self.repo / "entregas" / "nova.md").exists())
        self.assertEqual(self.estado()["placar"]["seguidos"], 0)
        self.religar.assert_called_once_with()


class Religar(unittest.TestCase):
    def test_a_senha_passa_so_pelo_canal(self):
        with mock.patch.object(servidor.os, "execv") as execv, \
                mock.patch.object(servidor, "print", create=True):
            servidor.religar()
        args = execv.call_args[0][1]
        self.assertNotIn(servidor.SENHA, " ".join(args))
        self.assertNotIn(servidor.SENHA, " ".join(os.environ.values()))
        self.assertEqual(servidor.herdar_senha(args[2:]), servidor.SENHA)
        self.assertEqual(servidor.herdar_senha([]), "")

    def test_a_versao_atual_passa_na_conferencia(self):
        ciclo.conferir_codigo()


if __name__ == "__main__":
    unittest.main()

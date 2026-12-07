"""Placar do M1. O Git e o GitHub são falsos; nada aqui toca em painel/dados/."""
import json, subprocess, unittest
from unittest import mock

from test_estado import COMMIT, PR, Base, estado

OUTRA = PR.replace("/7", "/8")


class Placar(Base):
    def setUp(self):
        super().setUp()
        self.github = {}  # PR -> (situação, data do merge); ausente: sem confirmação
        self.falso(estado.subprocess, "run", side_effect=self.rodar)
        self.aplicar("novo", "pedido")

    def rodar(self, comando, **_):
        if comando[0] != "gh":
            return mock.Mock(returncode=0, stdout="")
        self.assertEqual(comando[1:3], ["pr", "view"])  # o placar só consulta
        if comando[3] not in self.github:
            return mock.Mock(returncode=1, stdout="")
        situacao, quando = self.github[comando[3]]
        return mock.Mock(returncode=0, stdout=json.dumps({"state": situacao, "mergedAt": quando or None}))

    def entregar(self, pr=PR):
        self.e["parecer"] = {"pode": True, "commit": COMMIT}
        self.e["visual"] = {"commit": COMMIT}
        self.e["seguranca"] = {"situacao": "liberado", "commit": COMMIT}
        self.aplicar("entrega", pr, COMMIT)

    def proximo(self):
        return self.aplicar("novo", "seguinte")

    def seguidos(self):
        return self.e["placar"]["seguidos"]

    def test_merge_soma_uma_unica_vez(self):
        self.entregar()
        self.entregar()
        self.github[PR] = ("MERGED", "2026-01-01T00:00:00Z")
        self.proximo()
        self.assertEqual(self.seguidos(), 1)
        self.entregar()  # a mesma PR registrada de novo
        self.proximo()
        self.assertEqual(self.seguidos(), 1)

    def test_sem_merge_cancelado_ou_ideia_nao_somam_nem_zeram(self):
        self.e["placar"]["seguidos"] = 2
        self.proximo()  # cancelado ou ideia guardada: nunca há entrega
        for correcao in ("nao", "sim"):
            self.aplicar("correcao", correcao)
            self.entregar()
            self.github[PR] = ("OPEN", "")
            self.proximo()
            self.assertEqual(self.seguidos(), 2)
        self.github[PR] = ("CLOSED", "")
        self.proximo()
        self.assertEqual(self.seguidos(), 2)
        self.assertEqual(self.e["placar"]["pendentes"], [])

    def test_correcao_zera_e_nao_conta(self):
        self.e["placar"]["seguidos"] = 3
        self.aplicar("correcao", "sim")
        self.entregar()
        self.github[PR] = ("MERGED", "2026-01-01T00:00:00Z")
        self.proximo()
        self.assertEqual(self.seguidos(), 0)

    def test_vale_a_ordem_dos_merges(self):
        self.entregar()
        self.proximo()  # ainda sem confirmação
        self.aplicar("correcao", "sim")
        self.entregar(OUTRA)
        self.github[PR] = ("MERGED", "2026-01-02T00:00:00Z")
        self.github[OUTRA] = ("MERGED", "2026-01-01T00:00:00Z")
        self.proximo()
        self.assertEqual(self.seguidos(), 1)

    def test_sobrevive_a_novo_pedido_e_para_em_cinco(self):
        self.e["placar"]["seguidos"] = 5
        self.entregar()
        self.github[PR] = ("MERGED", "2026-01-01T00:00:00Z")
        self.proximo()
        self.proximo()
        self.assertEqual(self.seguidos(), 5)

    def test_sem_confirmacao_nada_se_perde(self):
        self.entregar()
        self.assertIn("conta depois", self.proximo())
        self.assertEqual(self.seguidos(), 0)
        self.github[PR] = ("MERGED", "2026-01-01T00:00:00Z")
        self.proximo()
        self.assertEqual(self.seguidos(), 1)

    def test_github_indisponivel_nao_derruba_o_novo_pedido(self):
        self.entregar()
        for erro in (FileNotFoundError(), subprocess.TimeoutExpired("gh", 20)):
            with self.subTest(erro=erro), mock.patch.object(estado.subprocess, "run", side_effect=erro):
                self.proximo()
                self.assertEqual(len(self.e["placar"]["pendentes"]), 1)

    def test_pedido_comecado_antes_do_placar_nao_conta(self):
        self.e = estado.vazio("antigo")
        del self.e["placar"]
        self.entregar()
        self.assertEqual(self.e["placar"], estado.placar_vazio())

    def test_correcao_exige_sim_ou_nao(self):
        with self.assertRaises(SystemExit):
            self.aplicar("correcao")


if __name__ == "__main__":
    unittest.main()

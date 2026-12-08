"""Merges das entregas: a contagem do M1 foi encerrada. O Git e o GitHub são falsos."""
import json, unittest
from pathlib import Path
from unittest import mock

from test_estado import COMMIT, PR, Base, estado

RAIZ = Path(__file__).resolve().parent.parent


class Merges(Base):
    def setUp(self):
        super().setUp()
        self.github = {}  # PR -> (situação, data do merge); ausente: sem confirmação
        self.falso(estado.subprocess, "run", side_effect=self.rodar)
        self.aplicar("novo", "pedido")

    def rodar(self, comando, **_):
        if comando[0] != "gh":
            return mock.Mock(returncode=0, stdout="")
        self.assertEqual(comando[1:3], ["pr", "view"])  # só consulta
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

    def test_merge_nao_altera_a_contagem_ja_guardada(self):
        guardada = {"seguidos": 5, "pendentes": [{"pr": PR, "correcao": True}], "contadas": []}
        self.e["placar"] = json.loads(json.dumps(guardada))
        self.entregar()
        self.github[PR] = ("MERGED", "2026-01-01T00:00:00Z")
        self.aplicar("conferir-merges")
        self.assertEqual(self.e["placar"], guardada)

    def test_pedido_novo_nao_conta_nem_fala_em_placar(self):
        self.entregar()
        self.github[PR] = ("MERGED", "2026-01-01T00:00:00Z")
        self.assertNotIn("Placar", self.proximo())
        self.assertNotIn("placar", self.e)

    def test_nenhum_aviso_cita_placar_e_correcao_ainda_exige_teste(self):
        for arquivo in ("painel/index.html", ".claude/agents/planejador.md", ".claude/skills/build/SKILL.md"):
            self.assertNotIn("placar", (RAIZ / arquivo).read_text().lower(), arquivo)
        for arquivo, trecho in ((".claude/agents/planejador.md", "exige um teste que reproduza a falha"),
                                (".claude/agents/revisor.md", "teste que reproduza a falha")):
            self.assertIn(trecho, (RAIZ / arquivo).read_text())


if __name__ == "__main__":
    unittest.main()

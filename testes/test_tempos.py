"""O total do agente fecha com as tarefas: linhas + "Fora das tarefas" = total."""
import io, unittest
from unittest import mock

from test_estado import COMMIT, Base, estado


class TotalFechaComAsTarefas(Base):
    def total(self, nome="construtor"):
        ag = self.agente(nome)
        return ag["tempo"] + (self.agora - ag["desde"] if ag["desde"] else 0)

    def linhas(self, nome="construtor"):
        """A mesma conta da tela: tarefa aberta só cresce com o agente trabalhando."""
        ag = self.agente(nome)
        return [(t.get("fim") or t.get("parada") or (self.agora if ag["desde"] else t["inicio"])) - t["inicio"]
                if t["inicio"] else 0 for t in ag["tarefas"]]

    def conferir(self, total, linhas, nome="construtor"):
        self.assertEqual((self.total(nome), self.linhas(nome)), (total, linhas))
        self.assertLessEqual(sum(linhas), total)  # a sobra é o "Fora das tarefas"

    def passar(self, segundos):
        self.agora += segundos

    def test_trabalho_fora_tarefa_aberta_e_nova_rodada(self):
        self.aplicar("tarefas", "construtor", "A", "B")
        self.relogio("SubagentStart", agent_id="a1")
        self.passar(15)  # fora das tarefas
        self.aplicar("iniciar", "construtor", "1")
        self.passar(100)
        self.aplicar("concluir", "construtor", "1")
        self.passar(5)
        self.aplicar("iniciar", "construtor", "2")
        self.passar(40)
        self.conferir(160, [100, 40])
        self.relogio("SubagentStop", agent_id="a1")  # B ficou aberta
        self.passar(1000)  # entre rodadas
        self.conferir(160, [100, 40])
        self.relogio("SubagentStart", agent_id="a2")
        self.passar(20)
        self.conferir(180, [100, 40])
        self.aplicar("iniciar", "construtor", "2")
        self.passar(30)
        self.conferir(210, [100, 70])
        self.aplicar("concluir", "construtor", "2")
        self.relogio("SubagentStop", agent_id="a2")
        self.passar(1000)
        self.conferir(210, [100, 70])

    def test_so_uma_tarefa_conta_por_vez(self):
        self.aplicar("tarefas", "construtor", "A", "B")
        self.relogio("SubagentStart")
        self.aplicar("iniciar", "construtor", "1")
        self.passar(10)
        self.aplicar("iniciar", "construtor", "2")  # sem concluir a primeira
        self.passar(10)
        self.aplicar("iniciar", "construtor", "2")  # repetido não perde o que já contou
        self.passar(10)
        self.aplicar("concluir", "construtor", "2")
        self.aplicar("concluir", "construtor", "1")
        self.passar(10)
        self.aplicar("concluir", "construtor", "2")  # repetido não estica
        self.conferir(40, [10, 20])

    def test_pausa_nao_passa_do_total(self):
        self.aplicar("tarefas", "construtor", "A", "B")
        self.relogio("SubagentStart")
        self.aplicar("iniciar", "construtor", "1")
        self.passar(10)
        self.aplicar("concluir", "construtor", "1")
        self.aplicar("iniciar", "construtor", "2")
        self.passar(50)
        self.aplicar("aguardar", "aprovar")
        self.passar(100)
        self.conferir(10, [10, 0])

    def test_tarefa_sem_o_agente_trabalhando_nao_cresce(self):
        self.aplicar("tarefas", "construtor", "A", "B")
        self.aplicar("iniciar", "construtor", "1")
        self.passar(30)
        self.conferir(0, [0, 0])
        self.aplicar("interrompido", "construtor")
        self.aplicar("concluir", "construtor", "2")
        self.conferir(0, [0, 0])

    def test_seguranca_conta_so_o_tempo_do_agente(self):
        preparada = {"situacao": "pendente", "commit": COMMIT}
        self.falso(estado.conferencia, "preparar", return_value=preparada)
        self.falso(estado.conferencia, "registrar", return_value=preparada)
        self.falso(estado.conferencia, "resumo", return_value="ok")
        self.aplicar("seguranca", "preparar")
        self.passar(7)  # antes de o agente começar
        self.conferir(0, [0], "seguranca")
        self.relogio("SubagentStart", "seguranca")
        self.passar(20)
        self.conferir(20, [20], "seguranca")
        self.relogio("SubagentStop", "seguranca")
        self.passar(9)  # até o registro
        with mock.patch.object(estado.sys, "stdin", io.StringIO("resposta")):
            self.aplicar("seguranca", "registrar")
        self.conferir(20, [20], "seguranca")


if __name__ == "__main__":
    unittest.main()

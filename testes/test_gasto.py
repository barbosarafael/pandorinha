"""Registro do gasto por agente e tarefa. Claude e gh são falsos: nada gasta consumo nem toca em painel/dados/."""
import json, sys, unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "painel"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import consumo, estado, gasto, obra, passos, pedido
from test_obra import Projeto
from test_pedido import Base

M = "claude-teste"


def tokens(entrada=0, saida=0, escrita=0, leitura=0):
    return {"entrada": entrada, "saida": saida, "cache_escrita": escrita, "cache_leitura": leitura}


def inicio(ident, entrada=10, saida=1):
    return {"type": "stream_event", "parent_tool_use_id": None, "event": {"type": "message_start", "message": {
        "id": ident, "model": M, "usage": {"input_tokens": entrada, "output_tokens": saida}}}}


def fim_da_mensagem(saida):
    return {"type": "stream_event", "parent_tool_use_id": None,
            "event": {"type": "message_delta", "usage": {"output_tokens": saida}}}


def usa(ident, uso, comando):
    return {"type": "assistant", "message": {"id": ident, "model": M, "usage": {"input_tokens": 10, "output_tokens": 1},
            "content": [{"type": "tool_use", "id": uso, "name": "Bash", "input": {"command": comando}}]}}


def voltou(uso, erro=False):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": uso, "is_error": erro}]}}


def resultado(entrada, saida, **extra):
    return {"type": "result", "subtype": "success", "is_error": False, "result": "ok",
            "modelUsage": {M + "[1m]": {"inputTokens": entrada, "outputTokens": saida}}, **extra}


class Medir(Base):
    def medir(self, *eventos, agente="construtor"):
        estado.ARQUIVO.write_text(json.dumps({"agentes": {agente: {"tarefas": [{"nome": "A"}, {"nome": "B"}]}}}))
        m = gasto.Medidor("p1", "um botão", agente)
        for evento in eventos:
            m.ler(json.dumps(evento))
        m.terminar()
        m.terminar()  # repetir não conta de novo
        return gasto.por_pedido()["p1"]["agentes"][agente]

    def test_divide_por_tarefa_e_a_soma_fecha(self):
        comando = "python3 painel/estado.py {} construtor {}"
        r = self.medir(
            inicio("m1"), usa("m1", "u1", comando.format("iniciar", 1)), voltou("u1"), fim_da_mensagem(5),
            inicio("m2"), usa("m2", "u2", comando.format("concluir", 1) + " && " + comando.format("iniciar", 2)),
            voltou("u2"), fim_da_mensagem(20),
            inicio("m3"), usa("m3", "u3", comando.format("concluir", 2)), voltou("u3"), fim_da_mensagem(30),
            inicio("m4"), fim_da_mensagem(40),
            resultado(45, 99))  # 5 de entrada e 4 de saída não aparecem em nenhuma mensagem
        self.assertEqual(r["total"], {M: tokens(45, 99)})
        self.assertEqual(r["tarefas"], {"A": {M: tokens(10, 20)}, "B": {M: tokens(10, 30)},
                                        "sem tarefa": {M: tokens(25, 49)}})
        self.assertEqual((r["acionamentos"], r["nao_medidos"], r["incompletos"]), (1, 0, 0))

    def test_custo_informado_soma_e_o_que_falta_nao_vira_zero(self):
        def agentes():
            (p,) = consumo.visao()["pedidos"]
            return (p["custo"], p["sem_custo"]), {a["nome"]: (a["custo"], a["sem_custo"]) for a in p["agentes"]}
        for valor in (None, 0, "1", True):  # nada disso é medida
            self.medir(resultado(10, 5, total_cost_usd=valor), agente="revisor")
        self.assertEqual(agentes(), ((None, 4), {"Revisor": (None, 4)}))
        self.medir(resultado(10, 5, total_cost_usd=0.5))
        self.medir(resultado(10, 5, total_cost_usd=0.25))
        self.assertEqual(agentes(), ((0.75, 4), {"Revisor": (None, 4), "Construtor": (0.75, 0)}))

    def test_linha_de_base_so_com_merge_e_custo_completo(self):
        def gastar(registro, *custos):
            for custo in custos:
                m = gasto.Medidor(registro, "x", "construtor")
                m.ler(json.dumps(resultado(10, 5, total_cost_usd=custo)))
                m.terminar()
        merges = [{"numero": n, "titulo": f"E{n}"} for n in (1, 2, 3, 4)]  # 4: feita pelo terminal, sem ligação
        with patch.object(consumo.ideias, "construidos", return_value=merges):
            self.assertEqual(consumo.visao()["base"]["entregas"], [])
            gastar("a", 0.5, 0.25, 0.25)  # US$ 1,00
            gastar("b", 2.0, 0.6)         # US$ 2,60
            gastar("c", 9.0, None)        # só em parte
            gastar("sem-merge", 50.0)
            for registro, numero in (("a", 1), ("b", 2), ("c", 3), ("sem-merge", 9), ("a", 1)):
                gasto.ligar_entrega(registro, f"https://github.com/o/r/pull/{numero}")
            base = consumo.visao()["base"]
        atual = base["atual"]
        self.assertAlmostEqual(atual["tipica"], 1.8)  # mediana de 1,00 e 2,60
        self.assertEqual((atual["entregas"], atual["fora"], atual["retrabalho"]), (2, 1, 2))
        self.assertEqual(len(gasto.acionamentos()), 8)  # a ligação não conta como gasto
        with patch.object(consumo.ideias, "construidos", side_effect=OSError):
            self.assertFalse(consumo.visao()["base"]["atual"])

    def test_comando_que_falhou_nao_abre_tarefa(self):
        r = self.medir(inicio("m1"), usa("m1", "u1", "python3 painel/estado.py iniciar construtor 1"),
                       voltou("u1", erro=True), inicio("m2"), resultado(20, 2))
        self.assertEqual(list(r["tarefas"]), ["sem tarefa"])

    def test_parou_no_meio_fica_incompleto_e_sem_nada_e_nao_medido(self):
        r = self.medir(inicio("m1"), fim_da_mensagem(7))
        self.assertEqual((r["total"], r["incompletos"]), ({M: tokens(10, 7)}, 1))
        gasto.arquivo().unlink()
        for eventos in ((), (resultado(0, 0),)):
            r = self.medir(*eventos)
            self.assertEqual((r["total"], r["tarefas"]), ("não medido", {}))
        self.assertEqual(gasto.por_pedido()["p1"]["total"], "não medido")

    def test_painel_morto_no_meio_fica_nao_medido_e_linha_cortada_nao_estraga(self):
        gasto.Medidor("p1", "x", "revisor")  # nunca termina
        with open(gasto.arquivo(), "a") as f:
            f.write('{"acionamento": "corta')
        gasto.Medidor("p1", "x", "revisor").terminar()
        r = gasto.por_pedido()["p1"]["agentes"]["revisor"]
        self.assertEqual((r["acionamentos"], r["nao_medidos"], r["total"]), (2, 2, "não medido"))

    def test_falha_ao_registrar_nao_levanta_nada(self):
        gasto.arquivo().mkdir()  # não dá para escrever
        m = gasto.Medidor("p1", "x", "revisor")
        for linha in ("lixo", "[]", '{"type": "stream_event"}'):
            m.ler(linha)
        m.terminar()
        pedido.pedir("um")
        self.assertEqual(self.terminar()["situacao"], "pronto")


def chama(ident, uso, nome, **entrada):
    return {"type": "assistant", "message": {"id": ident, "model": M, "usage": {"input_tokens": 10},
            "content": [{"type": "tool_use", "id": uso, "name": nome, "input": entrada}]}}


def devolve(uso, conteudo, **extra):
    return {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": uso, "content": conteudo}]}, **extra}


class OQueOcupou(Base):
    def medir(self, *eventos):
        m = gasto.Medidor("p1", "um botão", "construtor")
        for evento in eventos:
            m.ler(json.dumps(evento))
        m.terminar()

    def detalhe(self):
        (p,) = consumo.visao()["pedidos"]
        return p["agentes"][0]["detalhe"]

    def test_passos_conversa_e_itens_sem_guardar_textos(self):
        dentro = str(estado.RAIZ / "painel" / "gasto.py")
        pela_metade = {"tool_use_result": {"file": {"numLines": 2, "totalLines": 9}}}
        eventos = (
            inicio("m1", 100), chama("m1", "u1", "Read", file_path=dentro), devolve("u1", "SEGREDO" * 10),
            inicio("m2", 300), chama("m2", "u2", "Read", file_path=dentro), devolve("u2", "x" * 30),
            chama("m2", "u3", "Read", file_path="painel/gasto.py", offset=5), devolve("u3", "x" * 20),
            chama("m2", "u4", "Read", file_path="README.md"), devolve("u4", "x" * 9, **pela_metade),
            chama("m2", "u5", "Read", file_path="/etc/hostname"), devolve("u5", "x" * 8),
            inicio("m3", 200), chama("m3", "u6", "Bash", command="echo SEGREDO"),
            devolve("u6", [{"type": "text", "text": "x" * 500}]),
            chama("m3", "u7", "Grep", pattern="SEGREDO"), devolve("u7", "x" * 3),
            chama("m3", "u8", "Glob", pattern="SEGREDO"), devolve("u8", [{"type": "image"}]),
            chama("m3", "u9", "SEGREDO"), resultado(1, 1))
        self.medir(*eventos)
        self.assertNotIn("SEGREDO", gasto.arquivo().read_text())
        self.assertNotIn("/etc", gasto.arquivo().read_text())
        d = self.detalhe()
        self.assertEqual((d["passos"], d["menor"], d["maior"], d["incompleto"]), (3, 100, 300, False))
        self.assertEqual([(i["acao"], i["arquivo"], i["inteiro"], i["vezes"], i["caracteres"]) for i in d["itens"]], [
            ("Rodar comando", None, None, 1, 500), ("Ler", "painel/gasto.py", True, 2, 100),
            ("Ler", "painel/gasto.py", False, 1, 20), ("Ler", "README.md", False, 1, 9),
            ("Ler", "outro arquivo", True, 1, 8)])
        self.medir(*eventos[:3])  # outro acionamento, parado no meio, soma no mesmo agente
        d = self.detalhe()
        self.assertEqual((d["passos"], d["incompleto"]), (4, True))
        self.assertEqual((d["itens"][1]["vezes"], d["itens"][1]["caracteres"]), (3, 170))

    def test_sem_medida_e_nao_medido_nunca_zero(self):
        self.medir()
        gasto.anotar({"acionamento": "antigo", "pedido": "p1", "titulo": "x", "agente": "construtor",
                      "fim": 1, "completo": True, "total": {}, "tarefas": []})  # de antes deste registro
        d = self.detalhe()
        self.assertEqual((d["passos"], d["menor"], d["maior"], d["itens"], d["nao_medidos"]),
                         (None, None, None, [], 2))
        self.medir(inicio("m1"), chama("m1", "u1", "Bash", command="x"))  # a resposta não chegou
        (item,) = self.detalhe()["itens"]
        self.assertEqual((item["caracteres"], item["sem_tamanho"]), (None, 1))

    def test_medicao_forcada_a_falhar_nao_afeta_o_pedido_nem_o_gasto(self):
        for alvo in ("entender", "lista"):
            self.falso(passos.Passos, alvo, new=lambda *a: 1 / 0)
        self.medir(inicio("m1"), resultado(10, 5))
        self.assertEqual(gasto.por_pedido()["p1"]["total"], {M: tokens(10, 5)})
        self.assertIsNone(self.detalhe()["passos"])
        pedido.pedir("um")
        self.assertEqual(self.terminar()["situacao"], "pronto")


PLANEJADOR = """#!{python}
import json, sys, time
from pathlib import Path
aqui = Path(__file__).parent
if sys.argv[1:3] == ["auth", "status"]:
    print((aqui / "conta.json").read_text())
    sys.exit()
sys.stdin.read()
modo = (aqui / "modo").read_text()
print(json.dumps({inicio!r}), flush=True)
(aqui / "rodou").write_text("x")
if modo == "demora":
    time.sleep(60)
if modo == "falha":
    sys.exit("limite de uso atingido")
print(json.dumps({resultado!r}))
"""


class Planejamento(Base):
    def setUp(self):
        super().setUp()
        (self.pasta / "claude").write_text(PLANEJADOR.format(
            python=sys.executable, inicio=inicio("m1"), resultado=resultado(10, 50)))

    def unico(self):
        (r,) = gasto.por_pedido().values()
        return r["agentes"]["planejador"]

    def pronto(self):
        pedido.pedir("quero um botão")
        return self.terminar()

    def test_ajustes_e_falhas_somam_no_mesmo_pedido_e_o_descarte_mantem(self):
        s = self.pronto()
        pedido.ajustar(s["id"], "azul")
        s = self.terminar()
        self.modo("falha")
        pedido.ajustar(s["id"], "verde")
        s = self.terminar()
        pedido.descartar(s["id"])
        r = self.unico()
        self.assertEqual((r["acionamentos"], r["incompletos"], r["total"]), (3, 1, {M: tokens(30, 101)}))
        self.assertEqual(r["tarefas"], {"sem tarefa": r["total"]})
        self.modo("ok")
        self.pronto()
        self.assertEqual(len(gasto.por_pedido()), 2)  # o histórico anterior continua

    def test_desligar_e_reabrir_mantem_o_mesmo_pedido(self):
        s = self.pronto()
        self.modo("demora")
        (self.pasta / "rodou").unlink()
        pedido.ajustar(s["id"], "azul")
        self.esperar((self.pasta / "rodou").exists)
        pedido.encerrar()
        self.assertEqual((self.unico()["acionamentos"], self.unico()["incompletos"]), (2, 1))
        self.modo("ok")
        pedido.restaurar()
        pedido.ajustar(pedido.situacao()["id"], "verde")
        self.terminar()
        self.assertEqual(self.unico()["acionamentos"], 3)

    def test_tempo_esgotado_conta_o_que_se_viu(self):
        self.falso(pedido, "LIMITE", new=1)
        self.modo("demora")
        self.assertEqual(self.pronto()["situacao"], "falhou")
        self.assertEqual((self.unico()["incompletos"], self.unico()["total"]), (1, {M: tokens(10, 1)}))


# Roda dentro do Claude falso da construção: informa o gasto como o de verdade.
AGENTE = f"""
import builtins
nome = "Fazer" if papel == "construtor" else "Revisar"
def evento(x):
    builtins.print(json.dumps(x), flush=True)
if papel != "seguranca":
    estado.gravar("tarefas", [papel, nome])
    numero = len(json.loads(estado.ARQUIVO.read_text())["agentes"][papel]["tarefas"])
    evento({inicio("m1")!r})
    uso = {usa("m1", "u1", "COMANDO")!r}
    uso["message"]["content"][0]["input"]["command"] = f"python3 painel/estado.py iniciar {{papel}} {{numero}}"
    evento(uso)
    evento({voltou("u1")!r})
    evento({fim_da_mensagem(5)!r})
evento({inicio("m2")!r})
evento({fim_da_mensagem(20)!r})
def print(texto, **opcoes):
    m = json.loads(texto)
    if m.get("type") == "result":
        m["modelUsage"] = {resultado(20, 25)["modelUsage"]!r}
    builtins.print(json.dumps(m), **opcoes)
"""


class Construcao(Projeto):
    def setUp(self):
        super().setUp()
        (self.pasta / "gasto-falso.py").write_text(AGENTE)
        (self.pasta / "plano").write_text("PLANO completo")

    def construir(self):
        pedido.pedir("quero um botão")
        self.esperar(lambda: pedido.situacao()["situacao"] != "planejando")
        ident = pedido.situacao()["id"]
        pedido.aprovar(ident)
        obra.construir(ident)

    def agentes(self):
        (r,) = gasto.por_pedido().values()  # tudo no mesmo pedido
        return r["agentes"]

    def test_cada_agente_e_tarefa_do_planejamento_a_pr(self):
        self.construir()
        s = self.ate_o_fim()
        self.assertEqual(s["situacao"], "entregue", s["motivo"])
        a = self.agentes()
        self.assertEqual(set(a), {"planejador", "construtor", "revisor", "seguranca"})
        self.assertEqual(a["planejador"]["total"], "não medido")  # o planejador falso não informa gasto
        for nome, tarefa in (("construtor", "Fazer"), ("revisor", "Revisar")):
            self.assertEqual(a[nome]["total"], {M: tokens(20, 25)})
            self.assertEqual(a[nome]["tarefas"], {tarefa: {M: tokens(10, 20)}, "sem tarefa": {M: tokens(10, 5)}})
        self.assertEqual(a["seguranca"]["tarefas"], {"Conferir o que mudou": {M: tokens(10, 20)},
                                                     "sem tarefa": {M: tokens(10, 5)}})
        (p,) = gasto.por_pedido().values()
        self.assertEqual(p["total"], {M: tokens(60, 75)})
        (registro,) = gasto.por_pedido()
        self.assertEqual(gasto.entregas(), {int(s["pr"].rsplit("/", 1)[-1]): {registro}})

    def test_falha_e_nova_tentativa_contam(self):
        self.modo("falha")
        self.construir()
        self.assertEqual(self.ate_o_fim()["situacao"], "falhou")
        r = self.agentes()["construtor"]
        self.assertEqual((r["acionamentos"], r["incompletos"], r["total"]), (1, 1, {M: tokens(20, 25)}))
        self.modo("ok")
        obra.tentar(obra.situacao()["id"])
        self.assertEqual(self.ate_o_fim()["situacao"], "entregue")
        r = self.agentes()["construtor"]
        self.assertEqual((r["acionamentos"], r["incompletos"], r["total"]), (2, 1, {M: tokens(40, 50)}))

    def test_reprovacoes_contam_cada_rodada(self):
        self.modo("reprova")
        self.construir()
        self.assertEqual(self.ate_o_fim()["situacao"], "reprovado")
        a = self.agentes()
        self.assertEqual((a["construtor"]["acionamentos"], a["revisor"]["acionamentos"]), (2, 2))
        self.assertEqual(a["revisor"]["total"], {M: tokens(40, 50)})

    def test_cancelar_no_meio_conta_o_que_se_viu(self):
        self.modo("demora")
        self.construir()
        self.no_meio()
        obra.cancelar(obra.situacao()["id"])
        self.assertEqual(self.ate_o_fim()["situacao"], "cancelada")
        r = self.agentes()["construtor"]
        self.assertEqual((r["acionamentos"], r["incompletos"], r["total"]), (1, 1, {M: tokens(20, 25)}))

    def test_guardar_ideia_tambem_registra(self):
        obra.guardar_ideia("um atalho")
        self.ate_o_fim()
        self.assertIn("revisor", self.agentes())


if __name__ == "__main__":
    unittest.main()

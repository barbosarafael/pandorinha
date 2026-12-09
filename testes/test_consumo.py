"""Registro do consumo fora do painel, com um histórico de exemplo numa pasta temporária."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "painel"))
import consumo, estado, gasto, preco

M = "claude-teste"


def fala(texto, uuid="f", **extra):
    return {"type": "user", "uuid": uuid, "message": {"content": texto}, **extra}


def resposta(ident, entrada=10, saida=1, usa=(), **extra):
    return {"type": "assistant", "message": {
        "id": ident, "model": M, "stop_reason": "end_turn",
        "usage": {"input_tokens": entrada, "output_tokens": saida},
        "content": [{"type": "tool_use", "id": u, "name": n, "input": i} for u, n, i in usa]}, **extra}


def voltou(uso, texto="", erro=False):
    return {"type": "user", "message": {"content": [
        {"type": "tool_result", "tool_use_id": uso, "content": texto, "is_error": erro}]}}


def bash(uso, comando):
    return (uso, "Bash", {"command": comando})


def aciona(uso, agente):
    return (uso, "Agent", {"subagent_type": agente, "prompt": "SEGREDO do pedido"})


def soma(total):
    return 0 if total == "não medido" else sum(sum(x.values()) for x in total.values())


class Consumo(unittest.TestCase):
    def setUp(self):
        pasta = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, pasta)
        self.raiz = pasta / "projeto"
        self.claude = pasta / "claude"
        for alvo, nome, valor in ((estado, "RAIZ", self.raiz), (estado, "DADOS", pasta / "dados"),
                                  (estado, "ARQUIVO", pasta / "dados" / "estado.json")):
            p = mock.patch.object(alvo, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.claude)})
        p.start()
        self.addCleanup(p.stop)

    def conversa(self, nome, *eventos, cwd=None, agente=None, uso=None, pasta=None, modo="w"):
        cwd = str(cwd or self.raiz)
        destino = self.claude / "projects" / (pasta or consumo.apelido(cwd))
        if agente:
            destino = destino / nome / "subagents"
        destino.mkdir(parents=True, exist_ok=True)
        arquivo = destino / (f"agent-{uso}.jsonl" if agente else f"{nome}.jsonl")
        if agente:
            arquivo.with_suffix(".meta.json").write_text(json.dumps({"agentType": agente, "toolUseId": uso}))
        with open(arquivo, modo) as f:
            for n, evento in enumerate(eventos):
                f.write(json.dumps({"cwd": cwd, "sessionId": nome,
                                    "timestamp": f"2026-01-01T00:00:{n:02}", **evento}) + "\n")
        return arquivo

    def registrar(self):
        consumo.registrar()
        return consumo.resumo()

    def exemplo(self):
        self.conversa(
            "s1", fala("SEGREDO: uma dúvida"), resposta("avulsa", 100),
            fala("<command-message>build</command-message><command-name>/build</command-name>", "b1"),
            resposta("c1", usa=[aciona("t1", "construtor")], gitBranch="pandorinha/botao"),
            voltou("t1"), fala("<task-notification>fim</task-notification>"),
            resposta("c2", usa=[bash("a", 'python3 painel/estado.py aguardar "revisar e fazer o merge da PR"')]),
            voltou("a"), resposta("c3"),
            fala("obrigado"), resposta("avulsa2", 200))
        self.conversa(
            "s1",
            resposta("a1", usa=[bash("u0", 'python3 painel/estado.py tarefas construtor "Fazer"')]),
            voltou("u0", "1: Fazer"),
            resposta("a2", usa=[bash("u1", "python3 painel/estado.py iniciar construtor 1")]), voltou("u1"),
            resposta("a3", 20, 5), resposta("a3", 20, 30),  # a mesma mensagem em duas linhas
            agente="construtor", uso="t1")

    def test_separa_origens_pedido_agente_e_tarefa_e_as_somas_fecham(self):
        self.exemplo()
        r = self.registrar()
        origens = {k: soma(v["total"]) for k, v in r["origens"].items()}
        self.assertEqual(origens, {"conversa no terminal": 302, "coordenação do /build": 33,
                                   "agente do /build": 72})
        self.assertEqual(soma(r["total"]), 407)
        self.assertEqual(r["desde"], "2026-01-01T00:00:00")
        pedido = r["pedidos"]["build-b1"]
        self.assertEqual((pedido["branch"], soma(pedido["total"])), ("pandorinha/botao", 105))
        self.assertEqual(soma(r["pedidos"]["sem pedido"]["total"]), 302)
        self.assertEqual({k: soma(v["total"]) for k, v in pedido["agentes"].items()},
                         {"coordenação": 33, "construtor": 72})
        self.assertEqual({k: soma(v["total"]) for k, v in pedido["agentes"]["construtor"]["tarefas"].items()},
                         {"sem tarefa": 22, "Fazer": 50})
        self.assertNotIn("SEGREDO", consumo.arquivo().read_text())

    def test_repetir_nao_muda_e_apagar_a_conversa_mantem(self):
        self.exemplo()
        antes = self.registrar()
        tamanho = consumo.arquivo().stat().st_size
        self.assertEqual(self.registrar(), antes)
        consumo.arquivo_lidos().unlink()  # reler tudo também não duplica
        self.assertEqual(self.registrar(), antes)
        self.assertEqual(consumo.arquivo().stat().st_size, tamanho)
        shutil.rmtree(self.claude)
        self.assertEqual(self.registrar(), antes)

    def test_conversa_que_continua_ou_e_retomada_nao_conta_em_dobro(self):
        self.conversa("s1", resposta("m1", 10, 1))
        self.registrar()
        self.conversa("s1", resposta("m1", 10, 9), resposta("m2"), modo="a")
        self.conversa("s2", resposta("m1", 10, 9), resposta("m3"))  # cópia ao retomar
        self.assertEqual(soma(self.registrar()["total"]), 41)

    def test_pastas_antigas_a_parte_e_outros_projetos_fora(self):
        antiga = "/home/x/orca/workspaces/pandorinha/trout"
        self.conversa("s1", resposta("m1"))
        self.conversa("s2", resposta("m2", 50), cwd=antiga)
        self.conversa("s3", resposta("m3"), cwd="/home/x/outro")
        self.conversa("s4", resposta("m4"), cwd="/home/x/pandorinha-loja")
        r = self.registrar()
        self.assertEqual(soma(r["total"]), 62)
        self.assertEqual({k: soma(v["total"]) for k, v in r["pastas_antigas"].items()}, {antiga: 51})

    def test_o_que_o_painel_mediu_nao_entra_de_novo(self):
        m = gasto.Medidor("p1", "x", "construtor")
        m.ler({"type": "result", "session_id": "do-painel", "usage": {"input_tokens": 5}})
        m.terminar()
        self.conversa("do-painel", resposta("m1"))
        self.assertEqual(self.registrar()["total"], "não medido")
        self.assertEqual(soma(gasto.por_pedido()["p1"]["total"]), 5)

    def test_nao_medido_e_marcado_e_nao_vira_zero(self):
        sem_uso = resposta("c2")
        del sem_uso["message"]["usage"]
        self.conversa("s1", fala("<command-name>/build</command-name>", "b1"),
                      resposta("c1", usa=[aciona("t1", "revisor"), aciona("t2", "construtor")]),
                      voltou("t1"), voltou("t2", erro=True), sem_uso)
        r = self.registrar()
        agentes = r["pedidos"]["build-b1"]["agentes"]
        self.assertEqual((agentes["revisor"]["total"], agentes["revisor"]["nao_medidos"]), ("não medido", 1))
        self.assertNotIn("construtor", agentes)  # o acionamento recusado não rodou
        self.assertEqual(r["nao_medidos"], 2)
        # O histórico do agente chega depois: a marca de não medido sai.
        self.conversa("s1", resposta("a1"), agente="revisor", uso="t1")
        revisor = self.registrar()["pedidos"]["build-b1"]["agentes"]["revisor"]
        self.assertEqual((soma(revisor["total"]), revisor["nao_medidos"]), (11, 0))

    def test_agente_sem_a_conversa_fica_com_pedido_nao_identificado(self):
        self.conversa("s1", resposta("a1"), agente="construtor", uso="t1")
        self.assertEqual(list(self.registrar()["pedidos"]), ["pedido não identificado"])

    def test_falha_nao_atrapalha_o_trabalho(self):
        self.conversa("s1", {"type": "assistant", "message": "quebrada"}, resposta("m1", "texto"))
        self.conversa("s2", resposta("m2"))
        self.assertEqual(soma(self.registrar()["total"]), 11)
        shutil.rmtree(estado.DADOS)
        estado.DADOS.write_text("não é pasta")
        consumo.main()  # não levanta nada

    def test_hooks_registram_sozinhos_sem_escrever_nada(self):
        hooks = json.loads((RAIZ / ".claude" / "settings.json").read_text())["hooks"]
        for evento in ("SessionStart", "Stop", "SessionEnd"):
            self.assertIn("painel/consumo.py", hooks[evento][0]["hooks"][0]["command"])
        copia = self.raiz / "painel"
        shutil.copytree(RAIZ / "painel", copia, ignore=shutil.ignore_patterns("dados", "__pycache__"))
        self.conversa("s1", resposta("m1"), cwd=self.raiz.resolve())
        r = subprocess.run([sys.executable, str(copia / "consumo.py")], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
        self.assertIn('"m1"', (copia / "dados" / "consumo.jsonl").read_text())

    def test_visao_da_tela_junta_painel_e_terminal_e_as_somas_fecham(self):
        self.exemplo()
        self.conversa("s2", resposta("velha", 50), cwd="/home/x/orca/workspaces/pandorinha/trout")
        m = gasto.Medidor("p1", "um botão\nSEGREDO na segunda linha", "construtor")
        m.ler({"type": "result", "session_id": "do-painel",
               "usage": {"input_tokens": 5, "output_tokens": 2, "cache_read_input_tokens": 100}})
        m.terminar()
        gasto.Medidor("p1", "um botão", "revisor")  # começou e não terminou
        self.conversa("do-painel", resposta("repetida"))
        consumo.registrar()
        v = consumo.visao()

        def vale(x):
            return x["novos"] + x["reaproveitados"]

        total = vale(v["total"])
        self.assertEqual((total, v["total"]["reaproveitados"], v["total"]["nao_medidos"]), (565, 100, 1))
        self.assertEqual({k: vale(x) for k, x in v["origens"].items()}, {"painel": 107, "terminal": 458})
        self.assertEqual(vale(v["antigas"]), 51)
        for grupo in (v["dias"], v["pedidos"]):
            self.assertEqual(sum(map(vale, grupo)), total)
        for p in v["pedidos"]:
            self.assertEqual(sum(map(vale, p["agentes"])), vale(p))
            for a in p["agentes"]:
                self.assertEqual(sum(map(vale, a["tarefas"])), vale(a))
        self.assertEqual([x["dia"] for x in v["dias"]], sorted((x["dia"] for x in v["dias"]), reverse=True))
        self.assertEqual(v["pedidos"][-1]["nome"], "Sem pedido")
        nomes = {p["nome"]: p for p in v["pedidos"]}
        self.assertEqual(nomes["um botão"]["origem"], "painel")
        revisor = next(a for a in nomes["um botão"]["agentes"] if a["nome"] == "Revisor")
        self.assertEqual((revisor["medidos"], revisor["nao_medidos"]), (0, 1))
        self.assertTrue(any(n.startswith("Pedido do terminal de ") and n.endswith("(botao)") for n in nomes))
        self.assertNotIn("SEGREDO", json.dumps(v, ensure_ascii=False))

    def aviso(self, arquivo, claude, nome="s1"):
        return {"session_id": nome, "transcript_path": str(arquivo), "cost": {"total_cost_usd": claude}}

    def conhecida(self, ident="m1"):
        r = resposta(ident, 1000, 100)
        r["message"]["model"] = "claude-sonnet-5-5"
        return r

    def comecar(self, como="startup", nome="s1"):
        consumo.main(json.dumps({"hook_event_name": "SessionStart", "source": como, "session_id": nome}))

    def test_precos_batem_com_o_que_o_claude_code_informou(self):
        medidos = (("claude-sonnet-5-5", (2, 4, 2318, 648, 2318), 0.0093808),
                   ("claude-opus-5-5", (2, 161, 19396, 649, 0), 0.1003378),
                   ("claude-haiku-5-5", (2, 189, 122150, 649, 122150), 0.12265595),  # conversa longa
                   ("claude-haiku-5-5", (20799, 192, 0, 0, 0), 0.0021759))
        for modelo, valores, esperado in medidos:
            tokens = dict(zip((*gasto.TIPOS, "cache_1h"), valores))
            self.assertAlmostEqual(preco.custo(modelo, tokens), esperado, places=9)
        self.assertIsNone(preco.custo("claude-teste", {"entrada": 5}))

    def test_conversa_que_bate_deixa_de_ser_estimada(self):
        arquivo = self.conversa("s1", self.conhecida(), cwd=self.raiz)
        consumo.registrar()
        terminal = consumo.visao()["origens"]["terminal"]
        self.assertAlmostEqual(terminal["custo"], 0.003)
        self.assertEqual(terminal["estimado"], terminal["custo"])  # antiga: estimada, nunca zero
        self.assertIsNone(consumo.visao()["conferencia"])
        self.comecar()
        self.assertEqual(consumo.conferir(self.aviso(arquivo, 0.00305))["estado"], consumo.BATEU)
        consumo.conferir(self.aviso(arquivo, 0.00305))  # repetir não anota de novo
        self.assertEqual(len(consumo.conferencias()), 1)
        v = consumo.visao()
        self.assertEqual(v["origens"]["terminal"]["estimado"], 0)
        self.assertAlmostEqual(v["conferencia"]["diferenca"], 0.00005 / 0.00305)
        # Retomada depois: não confere o novo, mas o que já tinha batido continua.
        self.comecar("resume")
        c = consumo.conferir(self.aviso(arquivo, 0.01))
        self.assertEqual((c["estado"], c["motivo"]), (consumo.NAO_CONFERIDO, consumo.COMECOS["resume"]))
        self.assertEqual(consumo.visao()["origens"]["terminal"]["estimado"], 0)

    def test_acima_de_2_por_cento_nao_bate(self):
        arquivo = self.conversa("s1", self.conhecida())
        consumo.registrar()
        self.comecar("clear")
        self.assertEqual(consumo.conferir(self.aviso(arquivo, 0.0032))["estado"], consumo.NAO_BATEU)
        self.assertGreater(consumo.visao()["total"]["estimado"], 0)

    def test_sem_garantia_diz_o_motivo(self):
        arquivo = self.conversa("s1", self.conhecida())
        self.assertEqual(consumo.conferir(self.aviso(arquivo, 0.003))["motivo"], consumo.SEM_COMECO)
        self.comecar()
        self.assertIn("não informou", consumo.conferir(self.aviso(arquivo, None))["motivo"])
        self.conversa("s1", resposta("outro"), modo="a")  # modelo sem preço
        c = consumo.conferir(self.aviso(arquivo, 0.003))
        self.assertEqual((c["estado"], c["nosso"]), (consumo.NAO_CONFERIDO, None))
        self.assertIn("sem preço", c["motivo"])
        self.assertIsNone(consumo.conferir(self.aviso(arquivo.with_name("vazia.jsonl"), 0.1, "vazia")))

    def test_rodape_mantem_o_da_pessoa(self):
        self.claude.mkdir(parents=True)
        (self.claude / "settings.json").write_text(json.dumps(
            {"statusLine": {"type": "command", "command": "echo meu-rodape"}}))
        ajustes = json.loads((RAIZ / ".claude" / "settings.json").read_text())
        self.assertIn("painel/rodape.py", ajustes["statusLine"]["command"])
        copia = self.raiz / "painel"
        shutil.copytree(RAIZ / "painel", copia, ignore=shutil.ignore_patterns("dados", "__pycache__"))
        for entrada, nossa in (("{}", "não conferido: não consegui ler esta conversa"),
                               (json.dumps(self.aviso(copia / "nada.jsonl", 1)), "US$: aguardando a primeira resposta")):
            r = subprocess.run([sys.executable, str(copia / "rodape.py")], input=entrada,
                               capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout.splitlines()), (0, ["meu-rodape", nossa]))

    def test_visao_sem_dados_e_incompleto(self):
        v = consumo.visao()
        self.assertEqual((v["desde"], v["dias"], v["pedidos"], v["total"]["medidos"]), ("", [], [], 0))
        cortada = resposta("m1")
        del cortada["message"]["stop_reason"]
        self.conversa("s1", cortada)
        consumo.registrar()
        self.assertEqual(consumo.visao()["total"]["incompletos"], 1)


if __name__ == "__main__":
    unittest.main()


class LinhaDeBase(unittest.TestCase):
    def setUp(self):
        pasta = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, pasta)
        for alvo, nome, valor in ((estado, "DADOS", pasta), (estado, "ARQUIVO", pasta / "estado.json")):
            p = mock.patch.object(alvo, nome, valor)
            p.start()
            self.addCleanup(p.stop)
        self.pasta = pasta

    def gasto(self, pedido, agente, custo, n):
        gasto.anotar({"acionamento": f"{pedido}{agente}{n}", "pedido": pedido, "titulo": "t", "agente": agente,
                      "fim": 1.0, "completo": True, "total": {}, "custo": custo})

    def test_tipica_faixa_e_retrabalho_batem_com_o_gasto(self):
        for pedido, pr in (("a", 1), ("b", 2), ("c", 3)):
            gasto.ligar_entrega(pedido, pr)
        self.gasto("a", "construtor", 1.0, 1)
        self.gasto("b", "construtor", 2.0, 1)
        self.gasto("b", "construtor", 1.0, 2)  # voltou para retrabalho
        self.gasto("c", "construtor", None, 1)  # custo incompleto: fora
        feitas = [{"numero": n, "titulo": f"E{n}", "data": "", "desfeita": None} for n in (1, 2, 3, 4)]
        with mock.patch.object(consumo.ideias, "construidos", return_value=feitas):
            lista = consumo.entregas_feitas()
            r = consumo.resumo_da_base(lista)
        self.assertEqual([e["numero"] for e in lista], [1, 2, 3])  # a 4 não passou pelo painel
        self.assertEqual((r["entregas"], r["fora"], r["tipica"], r["minimo"], r["maximo"], r["retrabalho"]),
                         (2, 1, 2.0, 1.0, 3.0, 1))

    def test_congelada_nao_muda_sozinha(self):
        gasto.ligar_entrega("a", 1)
        self.gasto("a", "construtor", 1.0, 1)
        feitas = [{"numero": 1, "titulo": "E", "data": "", "desfeita": None}]
        with mock.patch.object(consumo.ideias, "construidos", return_value=feitas):
            self.assertTrue(consumo.congelar_base())
            self.gasto("a", "revisor", 5.0, 2)
            self.assertFalse(consumo.congelar_base())
            base = consumo.linha_de_base()
        self.assertEqual(base["congelada"]["tipica"], 1.0)
        self.assertEqual(base["atual"]["tipica"], 6.0)


class RaioX(unittest.TestCase):
    def medida(self, agente, custo, completo=True, pedido="painel:1"):
        return {"origem": "painel", "pedido": pedido, "agente": agente, "custo": custo, "completo": completo,
                "total": {"claude-sonnet-5-5": {"entrada": 10, "cache_leitura": 1_000_000}}}

    def test_sem_dados_avisa(self):
        r = consumo.raio_x([], None)
        self.assertEqual(r["itens"], [])
        self.assertTrue(r["aviso"])

    def test_ordena_e_limita_a_tres(self):
        lista = [self.medida("construtor", 1.0), self.medida("construtor", 0.5),
                 self.medida("revisor", 2.0, completo=False), self.medida("revisor", 1.0)]
        r = consumo.raio_x(lista, 4.5)
        custos = [i["custo"] for i in r["itens"]]
        self.assertEqual(custos, sorted(custos, reverse=True))
        self.assertLessEqual(len(r["itens"]), 3)
        self.assertEqual(r["itens"][0]["nome"], "Tentativas repetidas")
        self.assertAlmostEqual(r["itens"][0]["parte"], 2.0 / 4.5)


class Cortes(unittest.TestCase):
    def setUp(self):
        pasta = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, pasta)
        p = mock.patch.object(estado, "DADOS", pasta)
        p.start()
        self.addCleanup(p.stop)

    def e(self, n, custo, retrab=False):
        return {"numero": n, "titulo": "t", "custo": custo, "retrabalho": retrab}

    def test_um_corte_por_vez_e_antes_nao_muda(self):
        consumo.aplicar_corte("Tentativas repetidas", [self.e(1, 2.0), self.e(2, 4.0)])
        with self.assertRaises(ValueError):
            consumo.aplicar_corte("Retrabalho do Construtor", [self.e(1, 2.0)])
        novas = [self.e(1, 99.0), self.e(2, 99.0), self.e(3, 1.0)]
        c = consumo.cortes_visao(novas)["ativo"]
        self.assertEqual(c["antes"]["tipica"], 3.0)
        self.assertEqual(c["depois"]["entregas"], 1)  # só a entrega nova conta
        self.assertEqual(c["falta"], 2)

    def test_depois_vale_com_3_e_avisa_piora(self):
        consumo.aplicar_corte("Tentativas repetidas", [self.e(1, 2.0), self.e(2, 2.0)])
        bom = [self.e(1, 2.0), self.e(2, 2.0)] + [self.e(n, 1.0) for n in (3, 4, 5)]
        self.assertIn("Vale manter", consumo.cortes_visao(bom)["ativo"]["veredito"])
        ruim = [self.e(1, 2.0), self.e(2, 2.0)] + [self.e(n, 1.0, True) for n in (3, 4, 5)]
        r = consumo.cortes_visao(ruim)["ativo"]
        self.assertTrue(r["piorou"])

    def test_manter_libera_novo_corte(self):
        consumo.aplicar_corte("Tentativas repetidas", [self.e(1, 2.0)])
        consumo.encerrar_corte("mantido")
        self.assertIsNone(consumo.cortes_visao([])["ativo"])
        consumo.aplicar_corte("Retrabalho do Construtor", [self.e(1, 2.0)])
        with self.assertRaises(ValueError):
            consumo.aplicar_corte("Nome falso", [self.e(1, 2.0)])

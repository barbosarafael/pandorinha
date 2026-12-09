"""Fila de tarefas do Backlog: uma em andamento por vez, cada uma com seu plano, seu ok e sua PR.
A fila só pede planos: nunca aprova, constrói nem faz merge. Na dúvida, pausa e espera a pessoa.
Fica em painel/dados/fila.json (fora do Git)."""
import json, os, secrets, subprocess, threading

import ciclo, conversa, estado, ideias, obra, pedido

trava = threading.Lock()  # uma ação na fila por vez; a tela só lê e não espera por ela

Recusado = pedido.Recusado
FALHAS = (Recusado, obra.Falhou, OSError, ValueError, subprocess.SubprocessError)
RELIGADA = "O painel foi religado."
LISTA = ("A tarefa é grande e virou lista de entregas: guarde a lista no Chat e faça o merge, ou use Fazer de "
         "uma vez.")
LISTA_GUARDADA = "A tarefa virou lista de entregas, já guardada. Continuar segue com as demais."
ATUALIZACAO = "O merge foi feito, mas o painel não se atualizou: use Tentar atualizar no Chat."
PARADAS = {"falhou": "A construção falhou.", "reprovado": "A revisão reprovou.",
           "bloqueado": "A Segurança não liberou a PR.", "cancelada": "A construção foi cancelada.",
           "interrompida": "A construção foi interrompida.",
           "pausada": "O pedido chegou ao orçamento."}


def arquivo():
    return estado.DADOS / "fila.json"


def ler():
    """A fila guardada; None se não houver. Ilegível aparece pausada e sem tarefas: só dá para cancelar."""
    try:
        f = json.loads(arquivo().read_text())
        itens = [{"nome": str(x["nome"]), "situacao": str(x["situacao"]), "pr": str(x["pr"])} for x in f["itens"]]
        return {"id": str(f["id"]), "pausa": str(f["pausa"]), "itens": itens}
    except FileNotFoundError:
        return None
    except (OSError, ValueError, KeyError, TypeError):
        return {"id": "ilegivel", "pausa": "Não consegui ler a fila guardada.", "itens": []}


def guardar(f):
    arquivo().parent.mkdir(exist_ok=True)
    tmp = arquivo().with_suffix(".tmp")
    tmp.write_text(json.dumps(f, ensure_ascii=False))
    os.replace(tmp, arquivo())


def da_vez(f):
    """A primeira tarefa ainda sem desfecho; None quando acabou."""
    return next((x for x in f["itens"] if not x["situacao"]), None)


def no_painel(item):
    """O que o painel tem da tarefa da vez: ("pedido" ou "obra", situação); None se não for dela."""
    o = obra.situacao()
    tipo, s = ("obra", o) if o else ("pedido", pedido.situacao())
    if not item or s["situacao"] in ("livre", "terminal") or s.get("item") != item["nome"]:
        return None
    return tipo, s


def problema(demanda):
    """Por que a tarefa que está no painel não segue sozinha; vazio se segue."""
    tipo, s = demanda
    if tipo == "pedido":
        if s["situacao"] == "falhou":
            return "O planejamento falhou."
        return LISTA if s["situacao"] == "pronto" and s["tipo"] == "lista" else ""
    if s["tipo"] == "lista":
        return LISTA
    if s["situacao"] == "entregue":
        fase = ciclo.visao(s)["fase"]
        return "A PR foi fechada sem merge." if fase == "fechada" else ATUALIZACAO if fase == "falhou" else ""
    return PARADAS.get(s["situacao"], "")


def motivo_da_pausa(f, item):
    demanda = no_painel(item)
    if demanda:
        return problema(demanda) or f["pausa"]
    return f["pausa"] or "A tarefa da vez saiu do painel."


def visao():
    """O que a tela mostra; None sem fila."""
    f = ler()
    if not f:
        return None
    item = da_vez(f)
    pausa = motivo_da_pausa(f, item) if item else f["pausa"] or "A fila ficou sem tarefas."
    posicao = f["itens"].index(item) if item else len(f["itens"]) - 1
    itens = []
    for n, x in enumerate(f["itens"]):
        marca = {"feita": "Feita", "pulada": "Pulada", "lista": "Virou lista"}.get(x["situacao"])
        if not marca:
            if n == posicao:
                marca = "Pausada" if pausa else "Em andamento"
            else:
                marca = "Próxima: começa após seu merge" if n == posicao + 1 and not pausa else "Na fila"
        itens.append({"nome": x["nome"], "marca": marca})
    return {"id": f["id"], "passo": f"{f['id']}/{posicao}", "posicao": posicao + 1, "total": len(itens),
            "pausa": pausa, "itens": itens}


def concluir():
    arquivo().unlink(missing_ok=True)
    conversa.dizer("pandorinha", "Fila concluída.")


def comecar(escolhidas, conferir):
    """Guarda a fila na ordem do Backlog e pede o plano só da primeira."""
    try:
        marcadas = {(x["marco"], x["nome"]) for x in escolhidas}
    except (KeyError, TypeError):
        marcadas = set()
    if not marcadas:
        raise Recusado("Não comecei: não entendi o que pôr na fila. Recarregue o painel.")
    with trava:
        if arquivo().exists():
            raise Recusado("Já há uma fila. Cancele antes de começar outra.")
        conferir()
        try:
            backlog = ideias.backlog()
        except (OSError, subprocess.SubprocessError):
            raise Recusado("Não comecei: não consegui ler os marcos.")
        achadas = [x for x in backlog if (x["marco"], x["nome"]) in marcadas]
        if len(achadas) < len(marcadas):
            raise Recusado("Não comecei: alguma tarefa marcada já não está no Backlog. Recarregue o painel.")
        nomes = list(dict.fromkeys(x["nome"] for x in achadas))  # o mesmo nome não roda duas vezes
        pedido.pedir(nomes[0], True, item=nomes[0])
        guardar({"id": secrets.token_hex(8), "pausa": "",
                 "itens": [{"nome": x, "situacao": "", "pr": ""} for x in nomes]})


def seguir(f, conferir, preparar=False):
    """Pede o plano da tarefa da vez, com o painel livre. O que impedir vira o motivo da pausa."""
    if not da_vez(f):  # nada mais a pedir: não há o que conferir antes
        concluir()
        return False
    try:
        conferir()
        if preparar:
            if not obra.preparo.acquire(blocking=False):
                raise Recusado("Já estou preparando uma construção.")
            try:
                obra.preparar_projeto()  # a main em dia: só então dá para saber o que já foi feito
            finally:
                obra.preparo.release()
        while item := da_vez(f):
            if item["pr"]:  # uma PR desta tarefa ficou sem acompanhamento: não repetir
                merge = estado.merge_da_pr(item["pr"])
                if merge is None:
                    raise Recusado(f"Não consegui conferir no GitHub a PR desta tarefa ({item['pr']}).")
                if merge[0] == "MERGED":
                    item["situacao"] = "feita"
                    continue
                if merge[0] != "CLOSED":
                    raise Recusado(f"A PR desta tarefa ainda está aberta ({item['pr']}): faça o merge ou feche-a.")
                item["pr"] = ""
            if item["nome"] not in [x["nome"] for x in ideias.backlog()]:
                linhas = ideias.git("show", f"{ideias.MERGEADO}:marcos.md").splitlines()
                if ideias.marcas(linhas).get(item["nome"]):
                    item["situacao"] = "feita"
                    continue
                raise Recusado("A tarefa da vez já não está no Backlog: use Pular.")
            pedido.pedir(item["nome"], True, item=item["nome"])
            ciclo.esquecer()
            f["pausa"] = ""
            guardar(f)
            return True
        concluir()
    except FALHAS as motivo:
        f["pausa"] = str(motivo)
        guardar(f)
    return False


def pausada(passo):
    """A fila pausada que a pessoa está vendo; tela antiga é recusada. Chamado com a trava."""
    v = visao()
    if not v or v["passo"] != passo or not v["pausa"]:
        raise Recusado("A fila mudou. Recarregue o painel.")
    f = ler()
    item = da_vez(f)
    if not item:
        raise Recusado("A fila não tem como seguir: use Cancelar fila.")
    return f, item


def fechar(demanda):
    """Tira do painel o que parou, como o Descartar e o Encerrar do Chat: nada é apagado do que foi feito."""
    tipo, s = demanda
    if tipo == "pedido":
        return pedido.descartar(s["id"])
    if s["situacao"] in obra.RODANDO:
        raise Recusado("Espere a tarefa em andamento terminar.")
    if s["situacao"] == "entregue" and ciclo.visao(s)["fase"] in ("atualizando", "falhou"):
        raise Recusado(ATUALIZACAO)
    obra.encerrar(s["id"])


def continuar(passo, conferir):
    """Com a tarefa bem no painel, só despausa; com ela parada ou fora dele, pede o plano de novo."""
    if not trava.acquire(blocking=False):
        raise Recusado("Já estou cuidando da fila.")
    try:
        f, item = pausada(passo)
        demanda = no_painel(item)
        if demanda:
            motivo = problema(demanda)
            if not motivo:
                f["pausa"] = ""
                return guardar(f)
            if motivo in (LISTA, ATUALIZACAO):
                raise Recusado(motivo)
            item["pr"] = demanda[1].get("pr", "")
            guardar(f)
            fechar(demanda)
        else:
            with pedido.trava:
                pedido.conferir_livre()
        seguir(f, conferir, preparar=True)
    finally:
        trava.release()


def pular(passo, conferir):
    """A tarefa da vez sai da fila e continua no Backlog."""
    if not trava.acquire(blocking=False):
        raise Recusado("Já estou cuidando da fila.")
    try:
        f, item = pausada(passo)
        demanda = no_painel(item)
        if demanda:
            fechar(demanda)
        else:
            with pedido.trava:
                pedido.conferir_livre()
        item.update(situacao="pulada", pr="")
        guardar(f)
        seguir(f, conferir, preparar=True)
    finally:
        trava.release()


def tirar(ident, nome):
    """Uma tarefa que está esperando sai da fila e continua no Backlog. A da vez só sai por Pular."""
    with trava:
        f = ler()
        item = f and da_vez(f)
        esperando = f["itens"][f["itens"].index(item) + 1:] if f and f["id"] == ident and item else []
        saindo = next((x for x in esperando if x["nome"] == nome), None)
        if not saindo:
            raise Recusado("A fila mudou. Recarregue o painel.")
        f["itens"].remove(saindo)
        guardar(f)


def encerrar(ident):
    """Só desfaz a fila: o que está no painel e no Backlog continua como está."""
    with trava:
        f = ler()
        if not f or f["id"] != ident:
            raise Recusado("A fila mudou. Recarregue o painel.")
        arquivo().unlink()


def da_fila():
    """O que o painel tem da fila agora, para saber depois se a pessoa tirou."""
    f = ler()
    return f and no_painel(da_vez(f))


def saiu(demanda):
    """A pessoa descartou ou encerrou no Chat a tarefa da vez: a fila pausa."""
    if not demanda:
        return
    with trava:
        f = ler()
        item = f and da_vez(f)
        if not item or item["nome"] != demanda[1]["item"]:
            return
        tipo, s = demanda
        f["pausa"] = problema(demanda) or ("Você descartou a tarefa." if tipo == "pedido" else
                                           "Você encerrou a tarefa.")
        item["pr"] = s.get("pr", "")
        guardar(f)


def ao_ligar(entregue, sozinho, conferir):
    """entregue: a construção que acabou de entrar no ar (ciclo.ao_ligar). sozinho: o painel religou por
    conta própria depois de um merge; ligado pela pessoa, a fila volta pausada."""
    with trava:
        f = ler()
        item = f and da_vez(f)
        if not item:
            return
        if entregue and entregue["item"] == item["nome"] and entregue["tipo"] in ("", "lista"):
            item.update(situacao="lista" if entregue["tipo"] else "feita", pr="")
            if not da_vez(f):
                return concluir()
            if entregue["tipo"]:
                f["pausa"] = LISTA_GUARDADA
            elif sozinho and not f["pausa"]:
                guardar(f)
                if seguir(f, conferir) and da_vez(f):
                    conversa.dizer("pandorinha", f"Fila: PR{ciclo.numero(entregue['pr'])} entregue. Pedindo o plano "
                                                 f"da tarefa {f['itens'].index(da_vez(f)) + 1} de {len(f['itens'])}.")
                return
            else:
                f["pausa"] = f["pausa"] or RELIGADA
        elif not sozinho:
            f["pausa"] = f["pausa"] or RELIGADA
        guardar(f)

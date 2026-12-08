"""Fecha o ciclo: percebe o merge da PR aberta pelo painel, atualiza o projeto e pede para religar.
Só consulta o GitHub e traz a main (sem descartar nada): nunca faz merge nem envia nada.
Na dúvida, nada é contado nem atualizado."""
import json, os, subprocess, sys, threading, time

import anexos, conversa, estado, obra

INTERVALO = 15  # segundos entre as consultas ao GitHub
PAUSA = 3       # segundos para a tela mostrar o merge antes de o painel sair do ar
SEM_CONFERIR = "Não consegui conferir o merge no GitHub agora. Tento de novo sozinho; nada é contado até confirmar."

um_por_vez = threading.Lock()
memo = {"id": "", "fase": "esperando", "motivo": ""}  # da construção entregue que está no painel
ao_religar = None  # servidor.py liga aqui o religamento


def arquivo():
    """O que precisa sobreviver ao religamento."""
    return estado.DADOS / "ciclo.json"


def guardado():
    try:
        d = json.loads(arquivo().read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def guardar(dados):
    arquivo().parent.mkdir(exist_ok=True)
    tmp = arquivo().with_suffix(".tmp")
    tmp.write_text(json.dumps(dados))
    os.replace(tmp, arquivo())


def marcar(ident, fase, motivo=""):
    global memo
    memo = {"id": ident, "fase": fase, "motivo": motivo}


def numero(pr):
    fim = str(pr).rsplit("/", 1)[-1]
    return f" #{fim}" if fim.isdigit() else ""


def visao(o):
    """O que a tela mostra sobre o merge: esperando, sem_conferir, fechada, atualizando ou falhou."""
    m = memo
    if m["id"] != o["id"]:
        return {"fase": "esperando", "motivo": ""}
    return {"fase": "atualizando" if m["fase"] == "religando" else m["fase"], "motivo": m["motivo"]}


def entregue(ident=None):
    """A construção que terminou com PR e espera o merge; None se não houver."""
    o = obra.situacao()
    if not o or o["situacao"] != "entregue" or not o["pr"] or ident not in (None, o["id"]):
        return None
    return o


def registrar(pr):
    """Leva o merge (ou o fechamento) ao placar e ao avanço; False se ainda não deu para confirmar."""
    estado.gravar("conferir-merges", [])
    e = json.loads(estado.ARQUIVO.read_text())
    if any(p["pr"] == pr for p in e["placar"]["pendentes"]):
        return False
    if any(r["pr"] == pr for _, _, r in estado.em_andamento(e.get("avanco", {}))):
        return False
    if e.get("aguardando") in obra.VEZES:
        estado.gravar("liberar", [])
    return True


def conferir_codigo():
    """Versão que não liga não derruba o painel que está no ar."""
    r = subprocess.run([sys.executable, "-c", "import servidor"], cwd=estado.RAIZ / "painel",
                       capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise obra.Falhou("a versão nova do painel não liga: " + (r.stderr.strip().splitlines() or ["erro"])[-1])


def atualizar_projeto():
    obra.conferir_terminal()
    if obra.git("status", "--porcelain"):
        raise obra.Falhou("há mudanças não salvas no projeto")
    obra.git("switch", "main")
    obra.git("pull", "--ff-only")
    conferir_codigo()


def passo():
    """Uma conferência. Depois de PR fechada ou de falha ao atualizar, só a pessoa faz andar."""
    with um_por_vez:
        o = entregue()
        if not o or (memo["id"] == o["id"] and memo["fase"] in ("fechada", "falhou", "religando")):
            return
        merge = estado.merge_da_pr(o["pr"])
        # Enquanto atualiza, Encerrar espera.
        with obra.preparo:
            if not entregue(o["id"]):
                return
            if merge is None:
                return marcar(o["id"], "sem_conferir", SEM_CONFERIR)
            if merge[0] not in ("MERGED", "CLOSED"):
                return marcar(o["id"], "esperando")
            if not registrar(o["pr"]):
                return marcar(o["id"], "sem_conferir", SEM_CONFERIR)
            anexos.apagar(o["imagens"])  # com merge ou PR fechada, o pedido terminou
            if merge[0] == "CLOSED":
                conversa.dizer("pandorinha", f"PR{numero(o['pr'])} fechada sem merge. Nada foi contado.")
                return marcar(o["id"], "fechada")
            conversa.dizer("pandorinha", "MERGE CONFIRMADO. Atualizando o painel...")
            marcar(o["id"], "atualizando")
            time.sleep(PAUSA)
            try:
                atualizar_projeto()
                if o["tipo"] == "desfazer":  # só com a main nova dá para tirar a entrega do avanço
                    estado.gravar("conferir-merges", [])
                guardar({"situacao": "religando", "obra": o["id"], "pr": o["pr"]})
            except (obra.Falhou, obra.Recusado, OSError, subprocess.SubprocessError) as erro:
                conversa.dizer("pandorinha", f"MERGE CONFIRMADO, mas o painel não se atualizou. Motivo: {erro}")
                return marcar(o["id"], "falhou", str(erro))
            marcar(o["id"], "religando")
            if ao_religar:
                ao_religar()


def conferir():
    """Nenhum erro pode parar o acompanhamento nem passar em silêncio."""
    try:
        passo()
    except (Exception, SystemExit) as erro:
        o = entregue()
        if o:
            marcar(o["id"], "sem_conferir", f"Não consegui acompanhar o merge: {erro}")


def vigiar():
    while True:
        conferir()
        time.sleep(INTERVALO)


def tentar(ident):
    """O Tentar atualizar da pessoa."""
    if memo["id"] != ident or memo["fase"] != "falhou" or not entregue(ident):
        raise obra.Recusado("Não há atualização esperando uma nova tentativa.")
    marcar(ident, "atualizando")
    conversa.dizer("eu", "Tentar atualizar.")
    threading.Thread(target=conferir, daemon=True).start()


def ao_ligar():
    """Ligado já com a versão nova: libera o painel para o próximo pedido.
    Devolve a construção que acabou de entrar no ar; None se não houver."""
    d = guardado()
    if d.get("situacao") != "religando":
        return None
    o = obra.guardada()
    entrou = o if o and o["id"] == d.get("obra") else None
    if entrou:
        obra.arquivo().unlink()
    guardar({"situacao": "no_ar", "pr": d.get("pr", "")})
    conversa.dizer("pandorinha", f"Versão nova no ar. PR{numero(d.get('pr', ''))} entregue.")
    return entrou


def no_ar():
    """A PR que acabou de entrar no ar; vazio se não houver."""
    d = guardado()
    return d.get("pr", "") if d.get("situacao") == "no_ar" else ""


def esquecer():
    """Com um pedido novo, o aviso de versão nova sai da tela."""
    if no_ar():
        arquivo().unlink(missing_ok=True)

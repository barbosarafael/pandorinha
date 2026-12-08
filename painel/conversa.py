"""A conversa sobre a demanda atual, guardada em painel/dados/conversa.json (fora do Git).
Só registra o que já aconteceu, para a tela mostrar: nada é lido daqui para decidir ou retomar."""
import json, os, threading

import estado

trava = threading.Lock()


def arquivo():
    return estado.DADOS / "conversa.json"


def ler():
    try:
        d = json.loads(arquivo().read_text())
        return {"andamento": d.get("andamento"), "mensagens": list(d["mensagens"])}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"andamento": None, "mensagens": []}


def guardar(d):
    """Falha ao guardar a conversa não pode parar um pedido nem uma construção."""
    try:
        arquivo().parent.mkdir(exist_ok=True)
        tmp = arquivo().with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False))
        os.replace(tmp, arquivo())
    except OSError:
        pass


def dizer(quem, texto="", **extra):
    """quem: "eu" (a pessoa) ou "pandorinha". A Pandorinha não repete a mesma coisa em seguida."""
    mensagem = {"quem": quem, "texto": texto, **extra}
    with trava:
        d = ler()
        if quem == "pandorinha" and d["mensagens"][-1:] == [mensagem]:
            return
        d["mensagens"].append(mensagem)
        guardar(d)


def nova(pedido_da_pessoa, **extra):
    """Nova demanda começa limpa."""
    with trava:
        guardar({"andamento": None, "mensagens": [{"quem": "eu", "texto": pedido_da_pessoa, **extra}]})


def andamento(pedido_registrado):
    """O nome com que a construção registrou o pedido: outro pedido no andamento é outra demanda."""
    with trava:
        guardar({**ler(), "andamento": pedido_registrado})


def limpar():
    with trava:
        arquivo().unlink(missing_ok=True)

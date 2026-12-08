"""A fila de pedidos, guardada em painel/dados/fila.json (fora do Git): só texto, por ordem de chegada.
Nada sai dela sozinho: a pessoa começa o primeiro ou remove."""
import json, os, secrets, threading

import estado, pedido

trava = threading.Lock()
ILEGIVEL = "Não consegui ler a fila guardada."


def arquivo():
    return estado.DADOS / "fila.json"


def carregar():
    try:
        return [{"id": str(x["id"]), "texto": str(x["texto"])} for x in json.loads(arquivo().read_text())]
    except FileNotFoundError:
        return []
    except (OSError, ValueError, KeyError, TypeError):
        # Ilegível não é vazia: nada é gravado por cima.
        raise pedido.Recusado(ILEGIVEL)


def gravar(itens):
    destino = arquivo()
    destino.parent.mkdir(exist_ok=True)
    tmp = destino.with_suffix(".tmp")
    tmp.write_text(json.dumps(itens, ensure_ascii=False))
    os.replace(tmp, destino)


def ver():
    """Para a tela; None quando não dá para ler."""
    try:
        with trava:
            return carregar()
    except pedido.Recusado:
        return None


def por(texto):
    texto = pedido.conferir_texto(texto, "Escreva o que você quer antes de pôr na fila.")
    with trava:
        gravar([*carregar(), {"id": secrets.token_hex(8), "texto": texto}])


def remover(ident):
    with trava:
        itens = carregar()
        resto = [x for x in itens if x["id"] != ident]
        if len(resto) == len(itens):
            raise pedido.Recusado("Esse item já não está na fila.")
        gravar(resto)


def comecar(ident, com_senha):
    """Pede o plano do primeiro, como o Pedir. Ele só sai da fila se o pedido for aceito."""
    with trava:
        itens = carregar()
        if not itens or itens[0]["id"] != ident:
            raise pedido.Recusado("Não comecei: esse item já não é o primeiro da fila.")
        pedido.pedir(itens[0]["texto"], com_senha)
        gravar(itens[1:])

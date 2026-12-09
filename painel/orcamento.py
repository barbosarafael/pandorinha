"""Orçamento por pedido, em US$ de tabela (não é cobrança). Vale para os pedidos que começam depois de mudar."""
import json, os, time

import estado, gasto, preco

PADRAO = 10.0
MAXIMO = 100000.0


def arquivo():
    return estado.DADOS / "orcamento.json"


def arquivo_estouros():
    return estado.DADOS / "estouros.json"


def valor():
    try:
        v = float(json.loads(arquivo().read_text())["valor"])
        return v if 0 < v <= MAXIMO else PADRAO
    except (OSError, ValueError, KeyError, TypeError):
        return PADRAO


def definir(texto):
    """Guarda o novo orçamento. Levanta ValueError com o motivo se não servir."""
    try:
        v = float(str(texto).replace(",", "."))
    except ValueError:
        raise ValueError("Informe o orçamento em dólares, por exemplo 10 ou 7,50.")
    if not 0 < v <= MAXIMO or v != v:
        raise ValueError("O orçamento precisa ser maior que zero.")
    estado.DADOS.mkdir(exist_ok=True)
    tmp = arquivo().with_suffix(".tmp")
    tmp.write_text(json.dumps({"valor": round(v, 2)}))
    os.replace(tmp, arquivo())


def gasto_do_pedido(registro):
    """US$ já registrados no pedido; None se nada pôde ser medido."""
    p = gasto.por_pedido().get(registro)
    if not p or p["total"] == gasto.NAO_MEDIDO:
        return 0.0
    return preco.dos_modelos(p["total"]) or 0.0


def estourou(gasto_atual, limite):
    return limite > 0 and gasto_atual >= limite


def ler_estouros():
    try:
        d = json.loads(arquivo_estouros().read_text())
    except (OSError, ValueError):
        return []
    return [e for e in d if isinstance(e, dict)] if isinstance(d, list) else []


def anotar_estouro(registro, titulo, gasto_atual, limite):
    """Um por pedido: uma nova pausa do mesmo pedido atualiza a anterior."""
    lista = [e for e in ler_estouros() if e.get("registro") != registro]
    lista.append({"registro": registro, "titulo": str(titulo)[:120], "gasto": gasto_atual,
                  "orcamento": limite, "quando": time.time()})
    estado.DADOS.mkdir(exist_ok=True)
    tmp = arquivo_estouros().with_suffix(".tmp")
    tmp.write_text(json.dumps(lista[-200:], ensure_ascii=False))
    os.replace(tmp, arquivo_estouros())


def visao():
    """Para a aba Consumo: o orçamento de hoje e os pedidos que chegaram nele, do mais novo ao mais antigo."""
    estouros = []
    for e in sorted(ler_estouros(), key=lambda e: e.get("quando", 0), reverse=True):
        try:
            estouros.append({"titulo": str(e["titulo"]), "gasto": float(e["gasto"]), "orcamento": float(e["orcamento"]),
                             "passou": max(0.0, float(e["gasto"]) - float(e["orcamento"]))})
        except (KeyError, ValueError, TypeError):
            continue
    return {"valor": valor(), "padrao": PADRAO, "estouros": estouros[:20]}

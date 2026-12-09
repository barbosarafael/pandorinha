"""US$ de tabela por modelo, o mesmo que o Claude Code usa no /usage. Não é cobrança.
Os preços foram medidos em 09/12/2026 com o Claude Code 2.1.340, pelo custo que ele mesmo informa.
Modelo fora da tabela não tem valor ("não medido"), nunca zero. Se um preço mudar, a conferência deixa de bater."""
import re

# US$ por milhão de tokens: entrada, saída, cache gravado por 5 min, por 1 h e cache lido.
TABELA = {"claude-haiku-5-5": (0.1, 0.5, 0.125, 0.2, 0.01),
          "claude-sonnet-5-5": (2, 10, 2.5, 4, 0.1),
          "claude-opus-5-5": (4, 20, 5, 8, 0.2)}
# Mensagem com conversa maior que o limite custa mais: (limite em tokens, multiplicador).
LONGAS = {"claude-haiku-5-5": (100_000, 5)}


def custo(modelo, tokens, agente=False, uma_mensagem=True):
    """US$ de {tipo: tokens}, ou None. "cache_1h" é a parte do cache gravada por 1 h; sem ela, vale o que o
    Claude Code costuma usar: 1 h na conversa e 5 min nos agentes. O preço de conversa longa só dá para
    aplicar a uma mensagem, não a uma soma delas."""
    modelo = re.sub(r"-\d{8}$", "", str(modelo))
    if modelo not in TABELA or not tokens:
        return None
    entrada, saida, cache_5m, cache_1h, leitura = TABELA[modelo]
    t = {x: tokens.get(x, 0) for x in ("entrada", "saida", "cache_escrita", "cache_leitura")}
    longas = tokens.get("cache_1h", 0 if agente else t["cache_escrita"])
    longas = min(longas, t["cache_escrita"])
    valor = (t["entrada"] * entrada + t["saida"] * saida + (t["cache_escrita"] - longas) * cache_5m
             + longas * cache_1h + t["cache_leitura"] * leitura) / 1e6
    limite, vezes = LONGAS.get(modelo, (None, 1))
    if uma_mensagem and limite and t["entrada"] + t["cache_escrita"] + t["cache_leitura"] > limite:
        valor *= vezes
    return valor


def dos_modelos(modelos):
    """US$ de uma soma {modelo: {tipo: tokens}}; None se algum modelo não tem preço."""
    valores = [custo(m, t, uma_mensagem=False) for m, t in modelos.items()]
    return sum(valores) if valores and None not in valores else None

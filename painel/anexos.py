"""Imagens anexadas ao pedido, guardadas só neste computador em painel/dados/anexos/ (fora do Git).
Ficam até o pedido terminar ou ser cancelado. Imagem que não dá para usar é recusada com o motivo."""
import base64, binascii, re, secrets

import estado

MAXIMO = 3  # imagens por pedido, somando os ajustes
TAMANHO = 3_750_000  # bytes por imagem: o que o Claude aceita
LADO = 8000  # pixels
TIPOS = {"png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp"}
NOME = re.compile(r"[0-9a-f]{16}\.(png|jpg|gif|webp)")
NOTA = ("A pessoa anexou {} imagem(ns) a este pedido: elas vão nesta mensagem e fazem parte dele. "
        "Elas ficam só no computador dela: nunca as coloque no projeto, no Git nem na PR.")


class Recusada(Exception):
    pass


def pasta():
    return estado.DADOS / "anexos"


def extensao(dados):
    """Pelo conteúdo, não pelo nome do arquivo."""
    if dados.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if dados.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if dados.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if dados[:4] == b"RIFF" and dados[8:12] == b"WEBP":
        return "webp"
    return ""


def lados(tipo, dados):
    """(largura, altura) lidas do cabeçalho; (0, 0) se ele não disser."""
    def numero(inicio, tamanho, ordem="little"):
        return int.from_bytes(dados[inicio:inicio + tamanho], ordem)

    if tipo == "png" and dados[12:16] == b"IHDR":
        return numero(16, 4, "big"), numero(20, 4, "big")
    if tipo == "gif":
        return numero(6, 2), numero(8, 2)
    if tipo == "webp":
        formato = dados[12:16]
        if formato == b"VP8X":
            return numero(24, 3) + 1, numero(27, 3) + 1
        if formato == b"VP8 ":
            return numero(26, 2) & 0x3FFF, numero(28, 2) & 0x3FFF
        if formato == b"VP8L":
            bits = numero(21, 4)
            return (bits & 0x3FFF) + 1, (bits >> 14 & 0x3FFF) + 1
    if tipo == "jpg":
        i = 2
        while i + 9 <= len(dados) and dados[i] == 0xFF:
            marca = dados[i + 1]
            if marca == 0xFF:  # enchimento
                i += 1
            elif 0xC0 <= marca <= 0xCF and marca not in (0xC4, 0xC8, 0xCC):
                return numero(i + 7, 2, "big"), numero(i + 5, 2, "big")
            elif marca == 0x01 or 0xD0 <= marca <= 0xD7:  # sem tamanho
                i += 2
            else:
                i += 2 + numero(i + 2, 2, "big")
    return 0, 0


def conferir(imagens, ja=0):
    """O que veio da tela (texto em base64) como [(extensão, bytes)]. Nada é gravado aqui."""
    if not imagens:
        return []
    if not isinstance(imagens, list):
        raise Recusada("Não consegui ler as imagens.")
    if ja + len(imagens) > MAXIMO:
        raise Recusada(f"No máximo {MAXIMO} imagens por pedido, somando os ajustes.")
    conferidas = []
    for n, imagem in enumerate(imagens, 1):
        try:
            dados = base64.b64decode(imagem, validate=True)
        except (binascii.Error, ValueError, TypeError):
            raise Recusada(f"Não consegui ler a imagem {n}.")
        if len(dados) > TAMANHO:
            raise Recusada(f"A imagem {n} é grande demais: use até 3,7 MB.")
        tipo = extensao(dados)
        if not tipo:
            raise Recusada(f"O arquivo {n} não é uma imagem que dá para usar (PNG, JPG, GIF ou WebP).")
        if max(lados(tipo, dados)) > LADO:
            raise Recusada(f"A imagem {n} é grande demais: use até {LADO} pixels de lado.")
        conferidas.append((tipo, dados))
    return conferidas


def guardar(conferidas):
    """Grava todas ou nenhuma; devolve os nomes."""
    nomes = []
    try:
        for tipo, dados in conferidas:
            pasta().mkdir(parents=True, exist_ok=True)
            nomes.append(f"{secrets.token_hex(8)}.{tipo}")
            (pasta() / nomes[-1]).write_bytes(dados)
    except OSError:
        apagar(nomes)
        raise Recusada("Não consegui guardar as imagens neste computador.")
    return nomes


def ler(nome):
    """(tipo, bytes) de uma imagem guardada."""
    if isinstance(nome, str) and NOME.fullmatch(nome):
        try:
            return TIPOS[nome.rsplit(".", 1)[1]], (pasta() / nome).read_bytes()
        except OSError:
            pass
    raise Recusada("Uma imagem do pedido não está mais neste computador. Cancele e peça de novo.")


def apagar(nomes=None):
    """Sem nomes, apaga todas."""
    try:
        alvos = list(pasta().iterdir()) if nomes is None else [pasta() / x for x in nomes if NOME.fullmatch(str(x))]
        for alvo in alvos:
            alvo.unlink(missing_ok=True)
    except OSError:
        pass


def conteudo(texto, nomes):
    """A mensagem para um agente: só o texto, ou as imagens seguidas dele."""
    if not nomes:
        return texto
    blocos = []
    for nome in nomes:
        tipo, dados = ler(nome)
        blocos.append({"type": "image", "source": {"type": "base64", "media_type": tipo,
                                                   "data": base64.b64encode(dados).decode()}})
    return [*blocos, {"type": "text", "text": f"{texto}\n\n{NOTA.format(len(nomes))}"}]

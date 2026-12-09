#!/usr/bin/env python3
"""Gera as imagens ANTES (main) e DEPOIS (HEAD) do painel, com dados de exemplo.
As imagens ficam em painel/dados/fotos/, fora do Git. Uso: foto.py  |  foto.py falhou <motivo>"""
import json, subprocess, sys, tempfile, threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import estado, ideias

CHROME = "/usr/bin/google-chrome"
TELA = "painel/index.html"
TEXTOS = {"marcos.md", "guia.md"}  # o Backlog é lido do marcos.md
# Na imagem, o pedido de exemplo e o agente dele aparecem abertos.
ABERTOS = b'''consumoAbertos=new Set(['a','["a","Construtor"]']);'''


def exemplo():
    """Dados inventados: nada do pedido real aparece na imagem."""
    e = estado.vazio("exemplo: mostrar o total de pedidos na tela")
    for nome, ag in e["agentes"].items():
        ag.update(tarefas=[{"nome": "Tarefa de exemplo", "inicio": 1000, "fim": 1060}],
                  resultado=f"Resultado de exemplo do {nome}", tempo=90)
    commit = "a" * 40
    e["aguardando"] = "revisar e fazer o merge da PR"
    e["visual"] = {"situacao": "nada", "motivo": "", "commit": commit}
    e["parecer"] = {"pode": True, "motivo": "", "mudou": "Texto de exemplo sobre o que mudou.", "commit": commit}
    e["entrega"] = {"pr": "https://github.com/barbosarafael/pandorinha/pull/1", "commit": commit, "fabrica": []}
    return e


def exemplo_ideias():
    def lista(ident, nome, quantas):
        return {"id": ident, "nome": nome, "entregas": [
            {"numero": n, "nome": f"Entrega de exemplo {n}", "ganha": "texto de exemplo.", "pronta": "texto de exemplo."}
            for n in range(1, quantas + 1)]}
    feita = {"situacao": "feita", "pr": "https://github.com/barbosarafael/pandorinha/pull/1"}
    return ideias.marcar([lista("a", "Ideia de exemplo", 4), lista("b", "Ideia concluída de exemplo", 1)],
                         {"a": {"1": {**feita, "merge": "2026-01-15T12:00:00Z"},
                                "2": {"situacao": "andamento", "pr": ""}}, "b": {"1": feita}})


PLANO_DE_EXEMPLO = """- **Problema:** exemplo de plano com `trecho destacado`
- **Mudanças:**
  1. Primeira mudança de exemplo
  2. Segunda mudança de exemplo
- **Na tela:**
```
Antes          Depois
[ Botão ]      [ Botão ]  [ Outro ]
```
- **Precisa de você:**
  1. Pergunta de exemplo? **Se aprovar assim:** resposta de exemplo."""


def exemplo_pedido():
    """Um plano esperando o ok. A fila e a permissão pendente só aparecem em telas que ainda as mostram."""
    return {"situacao": "pausada", "id": "exemplo", "pedido": "exemplo: mostrar o total de pedidos na tela",
            "tipo": "plano", "texto": PLANO_DE_EXEMPLO, "correcao": True,
            "motivo": "Pausado: chegou ao orçamento (gasto US$ 10,00 / orçamento US$ 10,00). Continuar libera mais um orçamento; Encerrar para por aqui.",
            "conversa": [{"quem": "eu", "texto": "exemplo: mostrar o total de pedidos na tela"},
                         {"quem": "pandorinha", "titulo": "PLANO", "texto": PLANO_DE_EXEMPLO}],
            "fila_de_tarefas": {"id": "exemplo", "passo": "exemplo/0", "posicao": 1, "total": 3, "pausa": "",
                                "itens": [{"nome": f"Tarefa de exemplo {n}", "marca": m} for n, m in
                                          enumerate(("Em andamento", "Próxima: começa após seu merge", "Na fila"), 1)]},
            "fila": [{"id": str(n), "texto": f"Pedido de exemplo na fila {n}"} for n in (1, 2)], "permissoes": [{"id": "exemplo", "quem": "Construtor", "acao": "rodar um comando",
                                              "exato": "Bash\n[command]\ncomando de exemplo",
                                              "motivo": "Motivo de exemplo."}]}


def exemplo_marcos():
    return {"backlog": [*({"marco": "M0. Exemplo", "nome": f"Item de exemplo {n}"} for n in (1, 2)),
                        {"marco": "Ideias", "nome": "Ideia de exemplo guardada"}],
            "construidos": [{"numero": 1, "titulo": "Entrega de exemplo", "data": "15/01/2026"}]}


def exemplo_consumo():
    def no(milhares, **extra):
        return {"custo": milhares / 1000, "estimado": 0, "sem_custo": 0, **extra, "novos": milhares * 100,
                "reaproveitados": milhares * 900, "medidos": 1, "nao_medidos": 0, "incompletos": 0}
    tarefas = [no(100, nome="Tarefa de exemplo"), no(900, nome="sem tarefa")]
    def item(acao, vezes, caracteres, arquivo=None, inteiro=None):
        return {"acao": acao, "vezes": vezes, "caracteres": caracteres, "arquivo": arquivo, "inteiro": inteiro,
                "sem_tamanho": 0}
    detalhe = {"passos": 38, "menor": 18000, "maior": 92000, "nao_medidos": 0, "incompleto": False,
               "itens": [item("Ler", 3, 120000, "exemplo/tela.html", True), item("Rodar comando", 14, 41000),
                         item("Ler", 6, 22000, "exemplo/servidor.py", False), item("Buscar", 9, 12000),
                         item("Editar", 11, 4000)]}
    raio_x = {"aviso": "", "itens": [
        {"nome": "Tentativas repetidas", "detalhe": "acionamentos que pararam no meio e foram refeitos",
         "custo": 0.9, "parte": 0.3},
        {"nome": "Retrabalho do Construtor", "detalhe": "o Construtor refez a entrega no mesmo pedido",
         "custo": 0.6, "parte": 0.2},
        {"nome": "Contexto lido em excesso", "detalhe": "conversa relida do cache pelos agentes do painel",
         "custo": 0.3, "parte": 0.1}]}
    cortes = {"ativo": {"nome": "Tentativas repetidas", "estado": "ativo", "data": "2026-01-15",
                        "antes": {"entregas": 6, "retrabalho": 2, "tipica": 1.2},
                        "depois": {"entregas": 3, "retrabalho": 1, "tipica": 0.9}, "falta": 0,
                        "variacao": -0.25, "piorou": False,
                        "veredito": "Vale manter: custo caiu e o retrabalho não subiu."},
              "encerrados": []}
    orcamento = {"valor": 10.0, "padrao": 10.0, "estouros": [
        {"titulo": "Botão Remover", "gasto": 10.0, "orcamento": 10.0, "passou": 0.0},
        {"titulo": "Pedido de exemplo", "gasto": 11.4, "orcamento": 10.0, "passou": 1.4}]}
    return {"orcamento": orcamento, "raio_x": raio_x, "cortes": cortes, "desde": "2026-01-14", "total": no(3000), "media": {"custo": 1.8, "dentro": 12, "fora": 3},
"origens": {"painel": no(1000), "terminal": no(2000, estimado=1.2)},
            "conferencia": {"dia": "2026-01-15", "estado": "bateu", "motivo": "", "nosso": 0.84, "claude": 0.85,
                            "diferenca": 0.012},
            "antigas": no(500), "dias": [no(2000, dia="2026-01-15"), no(1000, dia="2026-01-14")],
            "pedidos": [no(1000, chave="a", nome="Pedido de exemplo", origem="painel", custo=0.94, sem_custo=1,
                           agentes=[no(750, nome="Construtor", tarefas=tarefas, detalhe=detalhe,
                                       custo=0.94, sem_custo=0),
                                    no(250, nome="Revisor", tarefas=[], custo=None, sem_custo=1)]),
                        {**no(2000, chave="sem pedido", nome="Sem pedido", origem="terminal", agentes=[],
                              custo=None, sem_custo=1), "nao_medidos": 1}]}


def git(*args):
    return subprocess.run(["git", *args], cwd=estado.RAIZ, capture_output=True, check=True, timeout=30).stdout


class Mudo(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def fotografar(html, destino):
    with tempfile.TemporaryDirectory() as tmp:
        site = Path(tmp) / "site"
        (site / "dados").mkdir(parents=True)
        # Tarefas, tempos, a aba Consumo e o começo da conversa ficam escondidos na tela: abertos aqui para a imagem.
        (site / "index.html").write_bytes(html.replace(b'<details id="detalhes">', b'<details id="detalhes" open>')
                                          .replace(b'<div id="consumo" hidden>', b'<div id="consumo">')
                                          .replace(b'max-height:340px;', b'')
                                          .replace(b'consumoAbertos=new Set();', ABERTOS))
        (site / "consumo.json").write_text(json.dumps(exemplo_consumo()))
        (site / "dados" / "estado.json").write_text(json.dumps(exemplo()))
        (site / "pedido.json").write_text(json.dumps(exemplo_pedido()))
        (site / "ideias.json").write_text(json.dumps(exemplo_ideias()))
        (site / "marcos.json").write_text(json.dumps(exemplo_marcos()))
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), partial(Mudo, directory=str(site)))
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        try:
            subprocess.run(
                [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                 f"--user-data-dir={tmp}/perfil", "--window-size=1000,3300", "--virtual-time-budget=3000",
                 # A página não alcança nada fora deste computador.
                 "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                 f"--screenshot={destino}", f"http://127.0.0.1:{servidor.server_port}/index.html#exemplo"],  # senha inventada: mostra os botões
                capture_output=True, check=True, timeout=60)
        finally:
            servidor.shutdown()
            servidor.server_close()
    if not destino.is_file() or not destino.stat().st_size:
        raise RuntimeError("o Chrome não gerou a imagem")


def gerar(alvo):
    """Fotografa o commit alvo. Devolve (situação, motivo): ok, nada (a tela não mudou) ou falhou."""
    estado.limpar_fotos()
    try:
        base = git("merge-base", "main", alvo).decode().strip()
        if not git("diff", "--name-only", base, alvo, "--", TELA):
            return "nada", ""
        fotos = estado.DADOS / "fotos"
        fotos.mkdir(parents=True)
        for nome, commit in (("antes", base), ("depois", alvo)):
            fotografar(git("show", f"{commit}:{TELA}"), fotos / f"{nome}.png")
        return "ok", ""
    except FileNotFoundError:
        motivo = "Chrome ou Git não encontrado neste computador"
    except subprocess.TimeoutExpired:
        motivo = "a geração da imagem demorou demais"
    except subprocess.CalledProcessError:
        motivo = "o Chrome ou o Git terminou com erro"
    except Exception as erro:
        motivo = str(erro)
    estado.limpar_fotos()
    return "falhou", motivo


def so_textos(alvo):
    """Só o conteúdo de marcos ou guia mudou (testes não contam): não existe antes e depois a mostrar."""
    base = git("merge-base", "main", alvo).decode().strip()
    nomes = git("diff", "--name-only", base, alvo).decode().splitlines()
    resto = {n for n in nomes if not n.startswith("testes/")}
    return bool(resto) and resto <= TEXTOS


def main():
    args = sys.argv[1:]
    # Resolvido uma vez só: a imagem e o registro são do mesmo commit.
    commit = estado.commit_atual()
    if not commit:
        sys.exit("não foi possível identificar o último commit")
    if args[:1] == ["falhou"] and args[1:]:
        estado.limpar_fotos()
        situacao, motivo = "falhou", " ".join(args[1:])
    elif not args:
        situacao, motivo = gerar(commit)
    else:
        sys.exit("uso: foto.py  |  foto.py falhou <motivo>")
    estado.gravar("visual", [situacao, commit, motivo])
    if situacao == "ok":
        print(f"Abra e confira as duas imagens:\n{estado.DADOS / 'fotos/antes.png'}\n{estado.DADOS / 'fotos/depois.png'}")
    elif situacao == "nada":
        print("Nada muda na tela.")
        if so_textos(commit):
            print("Só mudaram textos (marcos, Backlog ou guia): não há antes e depois a mostrar.")
    else:
        print(f"Sem imagem: {motivo}. O visual não foi conferido.")


if __name__ == "__main__":
    main()

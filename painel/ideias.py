"""O que já teve o merge da pessoa: listas de entregas, backlog dos marcos e construídos. Só lê o Git."""
import re, subprocess
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
# A cópia local da main do GitHub: o que está em branch ou sem merge não está nela.
MERGEADO = "refs/remotes/origin/main"
# A branch que desfaz uma entrega leva o número da PR desfeita.
DESFAZ = re.compile(r"pandorinha/desfazer-pr(\d+)-[0-9a-f]+")


def git(*args):
    return subprocess.run(["git", *args], cwd=RAIZ, capture_output=True, check=True,
                          timeout=10).stdout.decode("utf-8", "replace")


def entregas(texto):
    """As entregas numeradas, na ordem e com o texto da lista. As suposições ficam de fora."""
    blocos, aberto = [], False
    for linha in texto.splitlines():
        inicio = re.match(r"\s*(\d+)\.\s+(.*)", linha)
        if inicio:
            blocos.append([inicio[1], inicio[2]])
            aberto = True
        elif not linha.strip() or re.match(r"\W*(Suposições|Dúvidas)\b", linha):
            aberto = False
        elif aberto:
            blocos[-1][1] += " " + linha.strip()
    saida = []
    for numero, corpo in blocos:
        # Fora do formato, a entrega aparece inteira no nome: nada some.
        partes = re.fullmatch(r"(.*?)\s*\*\*Você ganha:\*\*\s*(.*?)\s*\*\*Pronta quando:\*\*\s*(.*)", corpo.strip())
        nome, ganha, pronta = partes.groups() if partes else (corpo.strip(), "", "")
        saida.append({"numero": int(numero), "nome": nome.removesuffix("."), "ganha": ganha, "pronta": pronta})
    return saida


def listas():
    """Uma por arquivo .md de entregas/; o nome vem do nome curto do arquivo."""
    arquivos = git("ls-tree", "-z", "--name-only", MERGEADO, "entregas/").split("\0")
    return [{"id": Path(a).stem, "nome": Path(a).stem.replace("-", " ").capitalize(),
             "entregas": entregas(git("show", f"{MERGEADO}:{a}"))}
            for a in sorted(arquivos) if a.endswith(".md")]


def backlog():
    """Os itens sem marca de feito nas seções de marco (M1, M2...). A seção Depois fica de fora."""
    marco, saida = "", []
    for linha in git("show", f"{MERGEADO}:marcos.md").splitlines():
        if linha.startswith("## "):
            marco = linha[3:].strip() if re.match(r"## M\d", linha) else ""
        item = re.match(r"- \[ \]\s+(.+)", linha)
        if marco and item:
            saida.append({"marco": marco, "nome": item[1].strip()})
    return saida


def merges():
    """(commit, número da PR, branch, corpo, data) de cada PR com merge, da mais recente à mais antiga."""
    for registro in git("log", "--first-parent", "--merges", "--format=%H%x1f%s%x1f%cI%x1f%b%x1e",
                        MERGEADO).split("\x1e"):
        partes = registro.strip().split("\x1f")
        pr = len(partes) == 4 and re.match(r"Merge pull request #(\d+) from [^/]+/(\S+)", partes[1])
        if pr:
            yield partes[0], int(pr[1]), pr[2], partes[3], partes[2]


def construidos():
    """As PRs com merge, da mais recente à mais antiga. O que só guardou lista ou ideia não construiu nada.
    A PR que desfaz não é uma entrega a mais: ela marca como desfeita a que desfez."""
    saida, desfeitas = [], {}
    for _, numero, branch, corpo, quando in merges():
        volta = DESFAZ.fullmatch(branch)
        if volta:
            desfeitas[int(volta[1])] = {"pr": numero, "data": data_do_merge(quando)}
            continue
        if branch.startswith(("pandorinha/lista-", "pandorinha/depois-")):
            continue
        titulo = next((x.strip() for x in corpo.splitlines() if x.strip()), branch)
        saida.append({"numero": numero, "titulo": titulo, "data": data_do_merge(quando),
                      "desfeita": desfeitas.get(numero)})
    return saida


def commit_do_merge(numero):
    """O commit com que a PR entrou na main; vazio se não houver."""
    return next((commit for commit, n, *_ in merges() if n == numero), "")


def desfeitas():
    """Os números, como texto, das PRs que já foram desfeitas com merge."""
    return {str(x["numero"]) for x in construidos() if x["desfeita"]}


def momento(merge):
    """A data do merge no fuso deste computador; None se não for legível."""
    try:
        return datetime.fromisoformat(merge.replace("Z", "+00:00")).astimezone()
    except (AttributeError, ValueError, OverflowError):
        return None


def data_do_merge(merge):
    """dd/mm/aaaa; vazio se não houver data legível."""
    m = momento(merge)
    return m.strftime("%d/%m/%Y") if m else ""


def merge_da_lista(id):
    """Quando a lista chegou à main pela primeira vez; vazio se o Git não souber dizer."""
    try:
        datas = git("log", "--first-parent", "--diff-filter=A", "--format=%cI", MERGEADO,
                    "--", f"entregas/{id}.md").split()
    except (OSError, subprocess.SubprocessError):
        return ""
    return datas[-1] if datas else ""


def duracao(lista, registro):
    """Do merge da lista ao merge da última entrega, nas duas maiores unidades.
    Vazio se faltar alguma data ou se elas não fizerem sentido."""
    inicio = momento(merge_da_lista(lista["id"]))
    fins = [momento(registro.get(str(e["numero"]), {}).get("merge")) for e in lista["entregas"]]
    if not inicio or not fins or not all(fins) or max(fins) < inicio:
        return ""
    minutos = int((max(fins) - inicio).total_seconds()) // 60
    if not minutos:
        return "menos de 1 min"
    dias, horas, minutos = minutos // 1440, minutos // 60 % 24, minutos % 60
    partes = [(dias, "dia" if dias == 1 else "dias"), (horas, "h"), (minutos, "min")]
    maior = next(i for i, (n, _) in enumerate(partes) if n)
    return " ".join(f"{n} {unidade}" for n, unidade in partes[maior:maior + 2] if n)


def marcar(listas, avanco):
    """Junta o avanço registrado: feita, andamento, proxima (a primeira não iniciada) ou pendente.
    Sem entrega em andamento em nenhuma lista, a próxima ganha o comando que o painel copia."""
    ocupado = any(r["situacao"] == "andamento" for registro in avanco.values() for r in registro.values())
    for lista in listas:
        registro, achou_proxima = avanco.get(lista["id"], {}), False
        for e in lista["entregas"]:
            r = registro.get(str(e["numero"]))
            if r:
                e["situacao"], e["pr"] = r["situacao"], r["pr"]
                if r["situacao"] == "feita":
                    e["data"] = data_do_merge(r.get("merge"))
            else:
                e["situacao"], e["pr"] = "pendente" if achou_proxima else "proxima", ""
                achou_proxima = True
                if e["situacao"] == "proxima" and not ocupado:
                    e["comando"] = f"/build próxima entrega da lista {lista['id']}"
        lista["feitas"] = sum(e["situacao"] == "feita" for e in lista["entregas"])
        lista["concluida"] = 0 < lista["feitas"] == len(lista["entregas"])
    return listas

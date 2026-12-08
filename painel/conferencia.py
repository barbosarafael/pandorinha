"""Conferência de segurança antes da PR: junta o que seria entregue, lê o veredito do agente e diz
se a PR pode abrir. Só lê o Git, menos em refazer(). Na dúvida, não libera.
Nada do texto do agente é guardado nem mostrado: as frases são daqui, para um segredo não se repetir."""
import re, secrets, subprocess, unicodedata

# (frase quando bloqueia, frase quando só avisa); segredo nunca é só aviso.
RISCOS = {
    "segredo": ("Uma senha ou chave ficou escrita no que seria entregue.", ""),
    "trava": ("Uma trava, permissão ou o bloqueio de merge ficou mais fraco.",
              "Uma trava ou permissão foi afrouxada, como o plano pediu."),
    "comando": ("Há um comando perigoso no que seria entregue.", "Há um comando que merece o seu olhar."),
    "fora": ("Há acesso a algo fora do projeto.", "Há um acesso fora do projeto que merece o seu olhar."),
    "outro": ("A Segurança encontrou um problema grave.", "Há um ponto de atenção de segurança."),
}
SEM_LUGAR = "não informado"
LIBERAM = ("liberado", "aviso")
TITULOS = {"liberado": "SEGURANÇA: nada encontrado, pode abrir a PR",
           "aviso": "SEGURANÇA: pode abrir a PR, com ATENÇÃO",
           "bloqueado": "PR NÃO ABERTA: problema de segurança",
           "incompleta": "PR NÃO ABERTA: conferência de segurança incompleta",
           "mudou": "PR NÃO ABERTA: o projeto mudou depois da conferência de segurança"}
LINHA = 1500  # linha maior é quebrada: a leitura não pode cortar o fim dela


def git(raiz, *args):
    r = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=raiz, capture_output=True,
                       timeout=120, check=True)
    return r.stdout.decode("utf-8", "replace")


def registro(situacao, motivo="", commit="", achados=()):
    return {"situacao": situacao, "motivo": motivo, "commit": commit, "achados": list(achados)}


def preparar(raiz, destino):
    """Grava em destino o que seria entregue e devolve o registro pendente (ou incompleto)."""
    destino.unlink(missing_ok=True)
    try:
        if not git(raiz, "branch", "--show-current").startswith("pandorinha/"):
            return registro("incompleta", "A conferência só vale em uma branch pandorinha/.")
        if git(raiz, "status", "--porcelain").strip():
            return registro("incompleta", "Há mudanças não salvas no projeto.")
        commit = git(raiz, "rev-parse", "HEAD").strip()
        cru = ("--text", "--no-textconv", "--no-ext-diff", "--no-renames")
        historico = ("log", "--diff-merges=first-parent", "--no-renames")
        trecho = f"main..{commit}"
        contas = git(raiz, *historico, "--numstat", "--format=", trecho)
        if any(x.startswith("-\t-\t") for x in contas.splitlines()):
            return registro("incompleta", "Há um arquivo que não dá para ler como texto.", commit)
        arquivos = sorted({x for x in re.split(r"[\0\n]", git(raiz, *historico, "--name-only", "-z", "--format=",
                                                              trecho)) if x})
        commits = git(raiz, *historico, *cru, "--patch", "--format==== commit %h%n%B", "--reverse", trecho)
        final = git(raiz, "diff", *cru, f"main...{commit}")
        codigo = secrets.token_hex(4)
        texto = "\n".join(["ARQUIVOS:", *arquivos, "", "COMMITS:", commits, "RESULTADO FINAL:", final,
                           f"FIM DA CONFERENCIA codigo={codigo}"])
        linhas = [x[i:i + LINHA] for x in texto.split("\n") for i in range(0, max(len(x), 1), LINHA)]
        destino.parent.mkdir(exist_ok=True)
        destino.write_text("\n".join(linhas) + "\n")
    except (OSError, subprocess.SubprocessError):
        return registro("incompleta", "Não consegui juntar o que seria entregue.")
    return {**registro("pendente", commit=commit), "codigo": codigo, "arquivos": arquivos}


def interpretar(texto, codigo, arquivos):
    """(situação, achados) do que o agente respondeu."""
    limpo = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().replace("**", "")
    vereditos = set(re.findall(r"(?im)^[\s#>*_`-]*SEGURANCA\s*:\s*[*_`]*(LIBERADO|AVISO|BLOQUEADO|INCOMPLETA)\b", limpo))
    vereditos = {v.upper() for v in vereditos}
    riscos = []  # [risco, onde]
    for linha in texto.replace("**", "").splitlines():
        m = re.match(r"[\s>*-]*(risco|onde)\s*:\s*`?(.*?)`?\s*$", linha, re.IGNORECASE)
        if not m:
            continue
        if m[1].lower() == "risco":
            nome = m[2].strip().lower()
            riscos.append([nome if nome in RISCOS else "outro", SEM_LUGAR])
        elif riscos and m[2] in arquivos:  # só um caminho que mudou é mostrado
            riscos[-1][1] = m[2]
    if "BLOQUEADO" in vereditos or any(r == "segredo" for r, _ in riscos):
        situacao = "bloqueado"
    elif not vereditos or "INCOMPLETA" in vereditos or codigo not in texto:
        return "incompleta", []
    else:
        situacao = "aviso" if "AVISO" in vereditos or riscos else "liberado"
    if situacao != "liberado":
        riscos = riscos or [["outro", SEM_LUGAR]]
    frase = 0 if situacao == "bloqueado" else 1
    return situacao, [{"risco": r, "motivo": RISCOS[r][frase], "onde": onde} for r, onde in riscos]


def atual(raiz, commit):
    """O projeto ainda é exatamente o que foi conferido?"""
    try:
        return (git(raiz, "rev-parse", "HEAD").strip() == commit
                and not git(raiz, "status", "--porcelain").strip())
    except (OSError, subprocess.SubprocessError):
        return False


def registrar(raiz, pendente, texto):
    """O registro final a partir da resposta do agente."""
    if not pendente or pendente.get("situacao") != "pendente":
        return pendente if pendente and pendente.get("situacao") == "incompleta" else \
            registro("incompleta", "Não havia conferência preparada.")
    commit = pendente["commit"]
    if not atual(raiz, commit):
        return registro("mudou", "Algo mudou durante a conferência.", commit)
    situacao, achados = interpretar(texto, pendente["codigo"], pendente["arquivos"])
    motivo = "A Segurança não conseguiu conferir tudo." if situacao == "incompleta" else ""
    return registro(situacao, motivo, commit, achados)


def revalidar(raiz, r):
    """O registro como vale agora, logo antes de abrir a PR."""
    if not r or r.get("situacao") == "pendente":
        return registro("incompleta", "A conferência de segurança não foi concluída.")
    if r.get("situacao") in LIBERAM and not atual(raiz, r.get("commit")):
        return registro("mudou", "Algo mudou depois da conferência.", r.get("commit", ""))
    return r


def resumo(r):
    linhas = [TITULOS.get(r["situacao"], TITULOS["incompleta"])]
    if r["motivo"]:
        linhas.append(r["motivo"])
    for a in r["achados"]:
        linhas += [a["motivo"], f"Onde: {a['onde']}"]
    return "\n".join(linhas)


def refazer(raiz):
    """Depois de um bloqueio: desfaz os commits ainda não enviados, mantendo todos os arquivos,
    para o que foi barrado não seguir no histórico. False se a branch já foi enviada ou não é da fábrica."""
    branch = git(raiz, "branch", "--show-current").strip()
    if not branch.startswith("pandorinha/") or git(raiz, "branch", "-r", "--list", f"origin/{branch}").strip():
        return False
    git(raiz, "reset", "--soft", git(raiz, "merge-base", "main", "HEAD").strip())
    return True

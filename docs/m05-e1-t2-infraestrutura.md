# E1-T2 — Infraestrutura antes do desenvolvedor

## Escopo e critérios

Base: `main`/`origin/main` em `8b6cabe`, após o merge confirmado do PR #62.
Árvore limpa na inspeção inicial. Implementação exclusivamente do E1-T2 no
fluxo existente: sem PM, tasks sequenciais, classificação de falhas posteriores
(E1-T3), reparo automático ou novas dependências.

O gate roda sob o lock existente, depois de `prepare_base` e antes da cópia
de trabalho, de `correct_until_ready` e de `run_opencode`. Falha produz
`status=falha`, `etapa=preparação`, código estável e zero correções. Não inicia
o desenvolvedor nem publicação.

## O que é verificado

- **Base Git:** reaproveita `prepare_base`: árvore limpa, base local comparada
  e confirmada contra a remota. Não duplica sincronização ou executa testes da base.
- **Docker:** comando disponível e daemon acessível.
- **Imagem:** `pandorinha-e05:local` inspecionável; o probe usa seu ID, sem pull.
- **Volume:** `pandorinha-e05-opencode-data` já existente, driver/escopo `local`,
  sem opções de driver. Outro layout é **não verificado**, não necessariamente
  indisponível.
- **Probe offline:** `/bin/sh` verifica `command -v opencode` e se
  `/etc/opencode/opencode.json` e `/data/opencode/opencode.db` são arquivos
  regulares, legíveis e não vazios. Não lê nem imprime o conteúdo.

O probe mantém UID/GID, capacidades removidas, `no-new-privileges`, limites
de processos/memória, raiz somente leitura e tmpfs de `/tmp`. Não monta
workspace, HOME do host ou socket Docker; não recebe credenciais no ambiente;
rede desativada. O volume local é acessado por bind **somente leitura** do
Mountpoint fornecido pelo mesmo daemon. Ao contrário de um mount de volume
nomeado, `--mount type=bind` não cria a origem ausente numa corrida com remoção.
Não há inicialização ou alteração do volume. A execução real não foi modificada.

Cada comando de inspeção tem prazo de 10 s; o probe tem 30 s. O nome e a label
de posse usam UUID gerado pelo host. Em sucesso, erro, timeout ou interrupção
tratável, `finally` procura apenas o nome exato e a label de posse e remove
somente o ID correspondente. Confirma ausência com nova listagem pelo nome
exato, sem filtrar por posse. Comandos de limpeza também têm prazo de 10 s.
Colisão com contêiner alheio não autoriza removê-lo. Ausência não confirmada
bloqueia com mensagem pedindo inspeção do host, mesmo que o probe tenha passado.
Após timeout, a listagem confirma ausência **naquele instante**: se o daemon
ainda estiver processando a criação, o contêiner pode aparecer depois. Não se
garante reconciliação dessa criação tardia; a execução permanece falha e pode
exigir inspeção do host. Não há retentativa nem desenvolvedor nesse caminho.
SIGKILL, queda do host/daemon e outras interrupções não tratáveis não têm
garantia de limpeza.

## Diagnóstico e apresentação no chat

`chat/lib/infrastructure-messages.json` é a tabela única de códigos/frases
fixas usada pelo host, pela apresentação e pela allowlist de persistência.
Há mensagens distintas para Docker ausente, daemon inacessível, imagem,
volume, layout não verificado, executável, configuração, banco, erro do probe,
timeout e limpeza não confirmada.

Exemplos exibidos no cartão em **preparação**:

- “Não foi possível acessar o daemon Docker.”
- “O banco de dados do OpenCode está ausente, vazio ou ilegível no volume.”
- “A verificação de infraestrutura excedeu o tempo limite.”
- “Não foi possível confirmar a remoção do contêiner de verificação; é necessária inspeção do host.”

Não propaga stdout/stderr, comandos, caminhos do host ou exceções livres.
Código desconhecido continua mostrando “A etapa não foi concluída.”.
As mensagens são preservadas após reinício pelo armazenamento existente.

## Hipótese investigada e limites

O primeiro `opencode --version`, sem volume e com `XDG_DATA_HOME=/data`,
retornou 1 sob as restrições propostas. Diagnóstico reproduzido em 04/12/2026,
sem rede, modelo ou credenciais:

```text
FileSystem.makeDirectory (/data/opencode/log)
EROFS: read-only file system, mkdir '/data'
```

Portanto, era uma tentativa de escrita do próprio comando, não evidência de
CLI ausente. `--version` foi removido: não é necessário para verificar presença
e metadados, e inicializá-lo ampliaria o probe sem comprovar acesso ao provedor.
O probe mínimo real retornou 0; sua ausência após limpeza foi confirmada.
`check_infrastructure()` implementado também passou no Docker local real,
incluindo sua própria confirmação de limpeza.

**Não garante:** funcionamento integral/inicialização da CLI, versão esperada,
semântica da configuração, integridade/escrita do banco, autenticação válida,
quota, rede/provedor/modelo, ferramentas específicas de demandas futuras,
publicação ou CI. É uma observação prévia, não uma reserva de infraestrutura:
recursos podem mudar depois do gate. Não elimina as ressalvas históricas de
isolamento nem trata falhas de infraestrutura posteriores ao início do agente.

## Evidências TDD

Jornadas derivadas do plano E1-T2: pré-requisito verificado falha → preparação
encerra sem desenvolvedor/correção; checks aprovados → desenvolvedor alcançado;
mensagem específica segura → persistida e recuperável.

- **RED** (`3a73bf9`): teste Python executado falhou pela ausência de
  `check_infrastructure`; teste JS falhou por mostrar a frase genérica em vez
  da específica. Comandos abaixo.
- **GREEN** (`b912f88`): os mesmos alvos passaram após gate e tabela de mensagens.
  Testes adicionais exercitam os checks shell com arquivos sintéticos e a limpeza.

| Garantia | Alvo | Tipo |
| --- | --- | --- |
| Sucesso preserva restrições e confirma limpeza | `tests/test_e1t2_infrastructure.py` | unitário |
| Falhas, timeout, interrupção e colisão não removem recursos alheios | mesmo arquivo | unitário |
| Metadados inválidos/layout não suportado não viram sucesso | mesmo arquivo | unitário |
| Shell distingue executável, arquivos ausentes/vazios e sucesso sem executar CLI | mesmo arquivo | subprocesso local |
| Cada código interrompe `main`, sem desenvolvedor/correção/publicação | mesmo arquivo | integração com mocks |
| Sucesso alcança desenvolvedor uma vez, depois do gate | mesmo arquivo | integração com mocks |
| Mensagens seguras e round-trip após reinício, inclusive código desconhecido | `chat/test/infrastructure.test.mjs` | integração |

```sh
python3 -m unittest discover -s tests -p test_e1t2_infrastructure.py
# 13 testes, OK (10 no primeiro GREEN)
cd chat
node --test test/infrastructure.test.mjs
# 1 teste com 12 cenários, PASS
```

Os testes existentes de execução posterior usam mock do novo limite externo,
assim como já faziam com a preparação Git e o desenvolvedor. Seus asserts de
correções, retenção, validação e CI continuam intactos.
Mocks não substituem o probe real; nenhum teste chama provedor/modelo.
Não há medição de cobertura ou ferramenta de lint independente exigida pelo CI;
não foram adicionadas dependências para esses fins.

## Validação local

Executadas sequencialmente, sem paralelismo:

1. `python3 -m unittest discover -s tests`: **116 testes, OK**.
2. Em `chat`, `npm ci`: **PASS**, zero vulnerabilidades reportadas.
3. Em `chat`, `npm test`: **101 testes, PASS**, sem skips.
4. Em `chat`, `npm run build`: **PASS**, incluindo TypeScript.
5. `git diff --check`: **PASS**. Inspeção dos arquivos alterados e documento
   novo; varredura limitada por padrões de chaves privadas/tokens não encontrou
   correspondências. Isso não comprova ausência absoluta de segredos.

Aceite no alvo: **verificado somente o preflight no Docker local existente**,
sem modelo; não foi executada uma demanda real de desenvolvimento ou uma
jornada de navegador. Publicação, CI remoto e revisão/merge humano são
estados separados desses resultados locais.

## Revisões ECC

Fluxo sequencial: planner → architect → code-reviewer antecipado →
implementação/TDD → code-reviewer final. O ajuste mínimo após diagnosticar o
`EROFS` recebeu **APROVADO_COM_RESSALVAS** na revisão antecipada.
A revisão independente final do diff, arquivos não rastreados e evidências
locais também recebeu **APROVADO_COM_RESSALVAS**, sem bloqueios. A ressalva
não bloqueante sobre criação tardia após timeout está explicitada acima.
A revisão não reproduziu os testes nem substitui CI ou revisão humana do PR.

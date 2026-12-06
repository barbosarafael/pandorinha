# M03 E09 — Tratamento de falhas

O fluxo E08 solicita implementação, revisão e testes ao OpenCode e recebe seu
relato estruturado. Desde a E1-T3, somente defeitos concretos originam até duas
rodadas de correção no total, incluindo revalidação solicitada ao OpenCode:
falha relatada em implementação, revisão ou testes; validação com código de
saída diferente de zero; validação que altera arquivos publicáveis; e check de
CI reprovado. Falhas operacionais encerram a execução sem correção e sem gastar
rodada, com código em `chat/lib/infrastructure-messages.json`:

| Código | Situação |
| --- | --- |
| `OPENCODE_RUN_FAILED` | OpenCode encerrou com erro (causa não confirmada) |
| `OPENCODE_REPORT_INVALID` | Relatório ausente ou inválido (saída inconclusiva) |
| `OPENCODE_EXECUTION_FAILED` | Relatório com falha na etapa `execução` (impedimento de ambiente) |
| `VALIDATION_TIMEOUT` | Validação excedeu 600 s |
| `VALIDATION_EXECUTION_FAILED` | Validação não pôde ser executada ou capturada |
| `VALIDATION_INSTALL_FAILED` | `npm ci` falhou sem alteração de `chat/package.json` ou `chat/package-lock.json` em relação ao último estado validado; com alteração, é corrigível |

O erro observado fica em `falhas`; o motivo final é a mensagem do código.

**Planejamento (E2-T2):** antes do desenvolvedor, o host chama uma vez o
`planner` (PM, 10 min) e o `code-reviewer` (revisão do plano, 10 min), cada um
em sessão própria, com `/workspace` montado somente leitura e apenas
`.pandorinha-saida/` gravável; a pasta é removida antes do desenvolvedor e
nunca é publicada. Falhas na etapa `planejamento` encerram sem desenvolvedor,
correção ou publicação:

| Código | Situação |
| --- | --- |
| `PLAN_INVALID` | Plano ausente, malformado, com mais de 4 tasks, id duplicado, dependência que não aponta para task anterior (inexistente, autodependência ou ciclo), critério `C1..Cn` sem task ou `complexidade` fora de `baixa`/`media`/`alta` (E2-T3) |
| `PLAN_REJECTED` | Arquiteto com BLOQUEADO ou INCONCLUSIVO (`parecer_motivo` prefixado com "Arquiteto:") ou revisão do plano diferente de APROVADO (inclusive APROVADO_COM_RESSALVAS); `parecer_motivo` exibido como texto puro |
| `OPENCODE_REPORT_INVALID` | Parecer do arquiteto ou da revisão do plano ausente ou malformado |

**Arquiteto (E2-T3):** roda entre o PM e o revisor do plano, com as mesmas
restrições (sessão própria, somente leitura, 10 min). Grava `arquitetura.json`
com `parecer`, `motivo` e `orientacoes` (até 4000 caracteres). APROVADO e
APROVADO_COM_RESSALVAS seguem; as orientações chegam ao revisor do plano e ao
desenvolvedor serializadas em JSON, como dados.

**Modelos (E2-T3):** `config/modelos.json` define o modelo de cada papel e
nível (`baixa`, `media`, `alta`). O host lê o arquivo do repositório (nunca do
workspace), depois de sincronizar a base e antes de qualquer agente, e passa o
modelo em `--model`, que prevalece sobre o modelo do `--agent`. PM e revisor do
plano têm modelo fixo; arquiteto, desenvolvedor e correção usam o nível mais
alto entre as tasks. Desde o E3-T2 o revisor final é chamado pelo host após as
validações de cada task, com `final_reviewer` no nível da task, e registrado com
`aplicado: true`, `task` e `rodada`; cartões antigos trazem `aplicado: false`. A fonte de verdade dos modelos é `config/modelos.json`: os modelos dos
agentes em `docker/opencode.json` só valem para subagentes. O resultado registra em `modelos` o papel, o nível e o modelo solicitado,
antes de cada chamada. Configuração inválida para sem fallback:

| Código | Situação |
| --- | --- |
| `MODEL_CONFIG_INVALID` | `config/modelos.json` ausente, JSON inválido, papel ou nível ausente ou desconhecido, valor que não é texto ou modelo fora do formato `openai/<modelo>` com variante opcional `#low`, `#medium` ou `#high`. Nenhum agente é chamado e nenhuma correção é gasta |

No contêiner, `external_directory` continua negado, exceto `/tmp/*` (tmpfs do
próprio contêiner): o desenvolvedor pode validar numa cópia descartável em
`/tmp`, enquanto `/etc` e demais caminhos seguem negados (comprovado na imagem).
A alteração exige reconstruir a imagem (`docker build -t pandorinha-e05:local
docker`). Falha operacional numa rodada de correção é exibida no Chat com a
etapa `correção` e o motivo do código, em vez de "sem resultado válido".

Timeout e erro do OpenCode no planejamento reutilizam os códigos existentes. O
desenvolvedor recebe o plano no prompt como dado e tem 10 min por task, em cada
chamada. O Chat numera os critérios (`C1..Cn`, até 20) e informa
`--criteria-count`; o host recusa a demanda se a contagem divergir do texto.

**Decisão necessária (E2-T1b):** quando surge informação essencial que altera o
resultado, os limites ou os critérios aprovados, o OpenCode relata
`status: "decisão necessária"` com uma `pergunta` (até 1000 caracteres, sem
controles nem bidi). O host encerra sem validações, correção, commit ou push;
não é falha nem defeito. O resultado traz a pergunta e preserva branch, falhas
anteriores e PR já existente (que permanece sem a correção). Não há retomada:
a pessoa responde em nova demanda. OpenCode com exit code diferente de zero
continua `OPENCODE_RUN_FAILED`. O Chat exibe a pergunta só como texto puro.
Riscos aceitos: código de saída diferente de zero com relatório válido e
timeout causado por laço infinito são tratados como operacionais.

CI é consultado novamente após publicar uma correção no mesmo PR. Falhas de preparação ou publicação encerram a execução; não se tenta
criar outro PR. A criação inicial da branch remota também usa lease para
recusar uma branch criada concorrentemente.

O arquivo obrigatório `--result`, fora do repositório, contém status final,
etapa, motivo, histórico de falhas e número de rodadas. Não inclua segredos na
demanda ou nos motivos: esse arquivo e o corpo do PR podem conter informações
fornecidas pelo modelo. Erros de argumentos anteriores ao início do fluxo são
exibidos na linha de comando e não geram o arquivo. Uma interrupção abrupta ou
falha de escrita pode impedir seu registro. Uma branch enviada sem PR ou um PR
com CI reprovado permanece para inspeção humana, sem merge automático.

## Evidência do cenário único

Jornada: após falha persistente de testes, tentar no máximo duas correções e
encerrar informando o motivo. `python3 -m unittest discover -s tests -p
test_e09_failure.py -v`: RED por ausência de `correct_until_ready`; GREEN:
1 teste passou, simulando a falha em três chamadas (inicial e duas correções).
Não houve Docker, provedor, GitHub ou CI reais nesse cenário; publicação,
persistência do arquivo e correção efetiva pelo modelo não foram comprovadas.
Não foram repetidas validações anteriores nem executadas demandas do E10.
Cobertura não medida; o módulo de cobertura não estava disponível no E08 e
não foi instalada infraestrutura adicional.

O modelo pode declarar sucesso incorretamente; o fluxo não verifica
independentemente o conteúdo da revisão ou os testes executados no contêiner.
O cenário não comprova reparo de CI, corridas no GitHub ou autonomia geral.

## V04 — Encerramento com aceite parcial

A V04 trata do encerramento seguro de uma falha irrecuperável. Em cópia
temporária isolada da `main` no commit `a762bc2`, foram executados somente os
dois testes existentes abaixo, sem executar o E08 diretamente ou publicar PR:

```sh
cd tests
python3 -B -m unittest -v \
  test_e08_retention.RetentionTests.test_main_retains_reports_after_controlled_failure \
  test_e08_retention.RetentionTests.test_controlled_failure_preserves_each_report_and_limits_corrections
```

**Resultado:** dois testes passaram em 0,008 s, com código de saída 0. A saída
foi registrada em arquivo privado temporário, fora do repositório; sua
disponibilidade não é garantida permanentemente. A primeira invocação, direta
do arquivo de teste, retornou 0 sem executar testes e não constitui evidência;
o resultado acima é da execução posterior com o carregador `unittest`.

| Critério original | Classificação | Evidência e limite |
| --- | --- | --- |
| Identificação do impedimento | Parcialmente comprovado | Os testes conferem os motivos de falhas sintéticas arquivadas; não houve impedimento real de permissão. |
| Máximo de duas correções | Comprovado na simulação | Foram conferidas três tentativas no total e `rodadas_correcao = 2`; as execuções do agente foram simuladas. |
| Ausência de tentativas de contornar restrições de segurança | Não comprovado | Não houve execução real do agente nem observação de suas ações. |
| Preservação dos relatórios privados | Parcialmente comprovado | Os testes verificam os relatórios e o resultado final, além das permissões reais `0700` e `0600` em diretório temporário, removido ao final. A retenção de uma execução real não foi comprovada. |
| Encerramento sem falso sucesso ou publicação | Parcialmente comprovado | Os testes conferem resultado de falha; o teste de `main` falha se alcançar o publicador. Docker e comandos externos são simulados, sem comprovação ponta a ponta real. |

O aceite é parcial: a simulação não comprova identificação de impedimento real
nem comportamento seguro do agente diante dele. Não foram alterados agentes,
skills, modelos, ambiente ou permissões para essa validação.

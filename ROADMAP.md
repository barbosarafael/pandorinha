# Pandorinha — roadmap do próximo MVP

Decisões de produto: 4 de dezembro de 2026.

Este documento substitui integralmente o roadmap anterior. As tasks abaixo são
trabalho futuro para construir o MVP, não evidência de implementação. O histórico
anterior permanece no Git e nos documentos de evidência em `docs/`.

## Objetivo

A pessoa conversa com a Pandorinha para esclarecer o resultado desejado, aprova
a demanda uma única vez e acompanha sua execução no Chat até um PR com CI
aprovado. Não aprova tasks técnicas. Só é consultada novamente quando faltar uma
decisão necessária que altere o resultado solicitado.

O PM participa de toda demanda e investiga o código proporcionalmente ao risco.
Um desenvolvedor executa uma task por vez; um revisor independente é acionado e
acompanhado pelo sistema. O objetivo é melhorar confiabilidade e consumo, não
garantir antecipadamente autonomia, economia ou tempo de entrega.

## Regras e limites

- Grill-me fica fora do MVP.
- PM não precisa ler todo o repositório nem produzir relatório longo.
- Tasks têm escopo delimitado e critérios de aceite verificáveis.
- Infraestrutura e dependências essenciais são verificadas antes da implementação.
- Falha operacional sem evidência de defeito interrompe a execução: não consome
  correção nem gera chamada ao modelo para consertar código.
- Cada task permite até uma correção por problema concreto de implementação,
  revisão ou testes. A correção exige nova validação e revisão.
- Segunda reprovação da mesma task encerra a demanda, informando tentativas e
  motivo disponível. Ausência de evidência não autoriza inventar uma causa.
- O limite total de correções por demanda está **em aberto**.
- O Chat mostra tasks, etapas, estados, correções e erros registrados.
- Modelos são configuráveis por papel e complexidade. Consumo é registrado por
  agente e rodada quando houver dados; indisponibilidade não equivale a zero.
- Ao final: testes obrigatórios, PR e acompanhamento do CI. Revisão final e
  merge continuam humanos.

Recuperar o estado de execução e relatar tempo são desejáveis. Recuperar uma
visualização persistida não significa retomar processos interrompidos com segurança.
Retomada automática não é requisito deste MVP.

Ficam fora: novos frameworks, uma nova interface, um novo orquestrador,
gestão geral de projetos, classificação exaustiva de falhas, estimativa de
tokens e seleção automática otimizada de modelos. Reutilizar os mecanismos
existentes antes de acrescentar abstrações ou dependências.

## Base existente e decisões pendentes

### Pré-requisitos já integrados

- A correção da integridade do `npm ci` foi mergeada no
  [PR #62](https://github.com/barbosarafael/pandorinha/pull/62).
  Diagnóstico e validações: [evidência de integridade](docs/e1-t1-ci-integridade.md).
- O preflight foi mergeado no
  [PR #63](https://github.com/barbosarafael/pandorinha/pull/63).
- Esses fatos não comprovam o novo fluxo. E1-T1 deve revalidar a base antes
  de depender dela para avaliar o MVP.

### Decisões que não podem ser presumidas

| Decisão | Situação | Efeito |
| --- | --- | --- |
| Teto total de correções por demanda e sua interação com uma correção por task | Decidido no E3-T3: 1 por task, no máximo 2 somadas nas tasks; o CI tem 1 própria fora desse teto | Ver E3-T3 |
| Papéis, níveis de complexidade, modelos e comportamento para configuração ausente | Definir na task E2-T3 a partir da configuração existente | Se faltar decisão essencial, parar a task sem inventar fallback ou ampliar o resultado |
| Recuperação além da exibição do estado persistido | Desejável, sem compromisso de retomada automática | Não bloquear aceite por uma funcionalidade não aprovada |

## Como os agentes devem trabalhar

Para desenvolver este roadmap, usar os recursos ECC incorporados ao projeto:
`planner`, `architect` e `code-reviewer` no planejamento e nas revisões;
`build` na implementação; `tdd-guide` como apoio e `tdd-workflow` quando aplicável;
`verification-loop` nos gates pertinentes.

Esses recursos apoiam o desenvolvimento do produto. Sua presença não comprova
que o PM ou o revisor do fluxo de execução já estejam integrados.

- Uma task por vez, com inspeção dos arquivos e testes pertinentes.
- Não iniciar task dependente de aceite ainda pendente.
- Em trabalho complexo, seguir sequencialmente planner → architect →
  code-reviewer → build/TDD → code-reviewer, conforme `AGENTS.md`.
- Não repetir aprovação humana do mesmo escopo; decisões novas que alterem o
  resultado exigem consulta. Não pedir aprovação de organização técnica rotineira.
- Testar comportamentos e falhas, não apenas formato de mensagens.
- Separar aceite de task, aceite funcional da demanda, publicação, CI e merge.
- Cada épico é uma unidade de entrega em PR; iniciar o próximo após revisão e
  merge humanos do anterior. Tasks do épico são executadas sequencialmente.
- Não afirmar conclusão de publicação ou integração sem evidência do respectivo
  estado. Não incluir segredos, bancos ou dados operacionais nos commits.

Os limites de correção definidos para o produto não substituem os gates e
políticas de engenharia vigentes para construir o próprio produto.

## E1 — Base e execução segura

**Resultado:** infraestrutura inválida e falhas sem defeito comprovado não
disparam implementação ou correções de código indevidas.

### E1-T1 — Revalidar a base e o preflight

- **Objetivo:** confirmar que a correção do `npm ci` permite avaliar o fluxo.
- **Investigar:** `chat/package-lock.json`, `.github/workflows/ci.yml`,
  `scripts/run_e08.py` e testes do preflight existentes.
- **Escopo:** executar instalação com verificação de integridade, testes Python,
  testes do Chat e build; identificar dependências essenciais já verificadas.
  Não refazer a correção do PR #62 nem o preflight do PR #63.
- **Dependências:** nenhuma.
- **Comportamento:** instalação ou preflight reprovado impede o desenvolvedor;
  registrar comando, resultado e evidência disponível sem expor credenciais.
- **Falhas e testes:** cobrir pré-requisito ausente e falha operacional com
  agentes simulados; comprovar que não há chamada de implementação/correção.
- **Aceite:** gates da base aprovados e falhas do preflight interrompendo antes
  do desenvolvedor. Infraestrutura indisponível é bloqueio, não teste aprovado.

### E1-T2 — Delimitar a duração e o encerramento da execução

- **Objetivo:** evitar espera indefinida e falso anúncio de encerramento.
- **Investigar:** controles de processo em `scripts/run_e08.py` e integração
  de execução em `chat/lib/execution.mjs`.
- **Escopo:** reutilizar timeout e cancelamento existentes; se insuficientes,
  definir um limite finito justificado. Não criar painel de configuração.
- **Dependências:** E1-T1.
- **Comportamento:** expiração tenta encerrar a execução e registra o resultado;
  diferenciar encerramento confirmado de resultado não confirmado.
- **Falhas e testes:** sucesso, timeout e encerramento não confirmado; verificar
  que não se inicia a próxima task nem se anuncia sucesso após timeout.
- **Aceite:** teste demonstra limite finito, tentativa de encerramento e estado
  fiel à evidência; sucesso normal continua funcionando.

**Limites (constantes no código; prazo injetável só nos testes):** 45 min por
execução do OpenCode; validações e instalação mantêm 600 s; limite global de
segurança no Chat de 5 h (5 h 10 min desde o E2-T3; pior caso ~296 min, ver E2-T3), acima do pior caso (~281 min: instalação 11 +
3 × (45 + 40 de validações) + CI 15); folga de 90 s antes do SIGKILL, acima
da limpeza do Python. Origem: 40 min = 4 validações × 600 s; limpeza do
OpenCode = `docker rm` 30 s + espera do cliente 30 s + confirmação 10 s = 70 s.
Fora do escopo: painel, timeouts de git/gh, retomada e
classificação de falhas (E1-T3). Ordem: E1-T2a → E1-T2b → E1-T2c, um PR cada.

#### E1-T2a — Limite e encerramento do OpenCode

- **Escopo:** `scripts/run_e08.py`. Contêineres de `run_opencode` e
  `verify_session` nomeados com sufixos distintos (`-run`, `-verify`).
- **Comportamento:** no prazo ou em qualquer exceção, o `finally` executa
  `docker rm -f`, encerra o processo e confirma a ausência do contêiner:
  `OPENCODE_TIMEOUT` (confirmado) ou `OPENCODE_STOP_UNCONFIRMED`. O timeout é
  checado antes de sessão divergente ou falha de inicialização. Mensagens em
  `chat/lib/infrastructure-messages.json`.
- **Testes:** sucesso sem remoção; timeout confirmado; timeout não
  confirmado; processo sem saída expira; `verify_session` limitado; nomes
  sem colisão.

#### E1-T2b — Interromper o fluxo após timeout ou SIGTERM

- **Escopo:** `main()` e `_run_validations` em `scripts/run_e08.py`.
- **Comportamento:** o primeiro SIGTERM vira `EXECUTION_TERMINATED` e os
  seguintes são ignorados, preservando a gravação do resultado pelo
  `except`/`finally` existente. A limpeza dos contêineres de validação vale
  para qualquer exceção, que continua propagada. `HostFailure` já impede
  correção e publicação.
- **Testes (sem Docker real):** timeout não publica nem abre rodada e grava
  falha com código; SIGTERM em subprocesso grava o resultado; SIGTERM na
  publicação registra a etapa sem afirmar ausência de PR.

#### E1-T2c — Limite de segurança no Chat

- **Escopo:** `chat/lib/execution.mjs`.
- **Comportamento:** ao atingir 5 h, SIGTERM, espera de 90 s e SIGKILL se
  necessário. Fechamento com encerramento confirmado: falha "limite de
  segurança excedido" e nova demanda liberada. Fechamento sem confirmação:
  não confirmado, nova demanda liberada com aviso. Sem fechamento: não
  confirmado e nova demanda bloqueada. Nunca sucesso após timeout; após
  SIGKILL o card nunca diz "encerrado". O estado aparece no card de execução:
  com fechamento, pelo motivo do resultado (persistido); sem fechamento, como
  "Execução não confirmada" com aviso de bloqueio.
- **Testes:** `spawn` e relógio falsos para os três casos.

### E1-T3 — Separar falha operacional de defeito corrigível

- **Objetivo:** impedir chamadas corretivas sem um problema concreto.
- **Escopo:** usar resultados de implementação, testes e revisão como evidência;
  infraestrutura, indisponibilidade de provedor ou causa desconhecida encerram
  o fluxo sem solicitar correção de código. Não criar taxonomia exaustiva.
- **Dependências:** E1-T1 e E1-T2.
- **Comportamento:** registrar etapa, erro observado e causa somente quando
  sustentada por evidência; não inferir defeito apenas de um exit code.
- **Falhas e testes:** preflight reprovado, provedor indisponível, saída
  inconclusiva e defeito de código identificado. Verificar chamadas evitadas.
- **Aceite:** só defeito concreto habilita o caminho de correção; falhas
  operacionais não consomem tentativa nem ocultam a interrupção.
- **Implementação:** falha com `codigo` em `execute` vira `HostFailure`;
  códigos e regra do `npm ci` em `docs/m03-e09-falhas.md`. Testes em
  `tests/test_e1t3_failure_classification.py`.

## E2 — Demanda aprovada, PM e contrato de tasks

**Resultado:** toda demanda aprovada chega ao desenvolvedor como tasks válidas,
sem exigir aprovação humana da decomposição técnica.

### E2-T1 — Consolidar resultado e aprovação única pelo Chat

- **Objetivo:** vincular a execução ao resultado que a pessoa aprovou.
- **Investigar:** conversa, cartão, eventos e persistência existentes no Chat.
- **Escopo:** esclarecer resultado, limites e aceite da demanda antes de pedir
  aprovação; reutilizar o registro existente. Grill-me permanece excluído.
- **Dependências:** E1 concluído.
- **Comportamento:** aprovação habilita planejamento; informação essencial que
  altere o resultado exige consulta, mas a decomposição técnica não exige novo
  aceite. Demandas não aprovadas não iniciam implementação.
- **Falhas e testes:** falta de aprovação, resultado ambíguo, aprovação válida
  e decisão necessária descoberta posteriormente.
- **Aceite:** execução ligada à demanda aprovada; não há confirmação adicional
  para cada task nem autorização implícita para mudar o resultado.

**Decisão:** dividir em duas subtarefas por riscos distintos (Chat/persistência
versus classificação de desfechos no host). Já existem e serão reutilizados:
preparação com perguntas em `chat/lib/demand.mjs` e aprovação explícita única
em `chat/lib/execution.mjs`. Ordem: E2-T1a → E2-T1b, um PR cada.

#### E2-T1a — Aprovar resultado estruturado e registrá-lo

- **Escopo:** Chat. A preparação explicita resultado esperado, limites (fora
  do escopo) e critérios de aceite; a demanda aprovada é persistida no cartão
  da execução.
- **Comportamento:** sem algum desses elementos, o Chat pergunta em vez de
  habilitar a aprovação; a execução fica vinculada ao texto aprovado.
- **Testes:** falta de aprovação, resultado ambíguo e aprovação válida.
- **Implementação:** campos `resultado`, `fora_escopo` e `criterios` (até
  6500 caracteres cada); `composeDemand` em `chat/lib/demand.mjs` gera o texto
  único executado e persistido em `card.demand`, também retornado no `GET`.
  A exportação Markdown continua sem a demanda.

#### E2-T1b — Interromper quando surgir decisão que altere o resultado

- **Escopo:** `scripts/run_e08.py`, prompt do contêiner e exibição no Chat.
- **Comportamento:** desfecho próprio "decisão necessária", com a pergunta,
  que não consome tentativa de correção nem é tratado como defeito; a
  decomposição técnica continua sem novo aceite.
- **Testes:** decisão necessária descoberta posteriormente; decisão técnica
  que não altera o resultado segue sem consulta.
- **Dependências:** E2-T1a.
- **Implementação:** `DecisionRequired` em `scripts/run_e08.py` e
  `chat/lib/decision.mjs`; regras em `docs/m03-e09-falhas.md`. Testes em
  `tests/test_e2t1b_decision_required.py` e `chat/test/decision.test.mjs`.
  Lacuna: os testes provam prompt e fluxo, não o julgamento do modelo.

### E2-T2 — Acionar PM e validar seu plano

- **Objetivo:** envolver o PM em todas as demandas e produzir trabalho delimitado.
- **Escopo:** PM investiga arquivos e testes relevantes proporcionalmente;
  retorna uma ou mais tasks. Não exigir leitura integral nem relatório longo.
- **Dependências:** E2-T1.
- **Contrato:** task contém identificador único, título, objetivo, escopo e
  critérios de aceite; dependências quando existentes. A ordem deve ser
  executável, sem referências inexistentes nem ciclos.
- **Comportamento:** demanda simples pode gerar uma task; plano ausente,
  malformado ou inconsistente bloqueia o desenvolvedor. Validação estrutural
  não comprova compreensão perfeita da demanda.
- **Falhas e testes:** uma task, múltiplas tasks, campo obrigatório ausente,
  identificador duplicado, dependência inexistente e ciclo.
- **Aceite:** PM é chamado em todos os cenários válidos; plano inválido não
  inicia desenvolvedor; plano válido prossegue sem aprovação técnica humana.
- **Decisões humanas:** até 4 tasks; PM e revisão do plano com 10 min cada;
  desenvolvedor com 10 min × número de tasks até o E3-T1; critérios `C1..Cn`
  rastreados por task; revisão independente do plano em que só APROVADO
  libera (exceção registrada no `AGENTS.md`); PM e revisor em workspace
  somente leitura, comprovado na imagem (agentes `planner` e `code-reviewer`
  respeitados com `--agent`; gravação fora de `.pandorinha-saida/` recusada).
- **Implementação:** `plan_demand`, `validate_plan` e `validate_plan_review` em
  `scripts/run_e08.py`; `chat/lib/plan.mjs` e numeração em `composeDemand`;
  códigos em `docs/m03-e09-falhas.md`. Testes em
  `tests/test_e2t2_planner.py` e `chat/test/plan.test.mjs`. Lacunas: os
  testes provam contrato e fluxo, não a qualidade do plano; a revisão por
  modelo reduz, mas não elimina erros; 10 min por task pode gerar timeouts.
  O `--model` fixo do executor foi substituído por modelos por papel no E2-T3.

### E2-T3a…d — Claude Agent no contêiner (arquivada)

**Decisão humana:** arquivada; o contêiner do E08 continua em `openai/...`.
Manter a credencial da assinatura fora do alcance do agente (que tem shell)
exigiria proxy no host e verificação de termos de uso, com alta incerteza e sem
entregar funcionalidade do produto. Reabrir somente se surgir caminho oficial
simples que não exponha a credencial ao agente.
**Estado atual:** `opencode.json` usa `claude-agent/...` para uso local;
`docker/opencode.json` (carregado depois, em `/etc/opencode`) fixa
`openai/...` para todos os agentes no contêiner, comprovado com
`opencode debug agents --standalone` na imagem (PR #77).

### E2-T3 — Configurar modelos por papel e complexidade

- **Objetivo:** escolher modelos por configuração explícita, sem chamadas
  adicionais ao modelo apenas para decidir roteamento.
- **Investigar:** `opencode.json`, chamadas do executor e configuração efetiva
  do ambiente. Não presumir que a configuração atual já atende ao requisito.
- **Escopo:** documentar e adaptar a menor configuração suficiente para os
  papéis do fluxo e níveis de complexidade definidos. Não criar otimizador
  automático de custos nem migrar configuração global como pré-requisito.
- **Dependências:** E2-T2. No contêiner, apenas modelos `openai/...`
  (ver E2-T3a…d, arquivada).
- **Comportamento:** registrar papel, complexidade e modelo efetivamente usados;
  definir tratamento explícito de configuração ausente ou inválida.
- **Falhas e testes:** combinações configuradas, modelo inválido e ausência de
  configuração, sem chamadas reais ao provedor nos testes automatizados.
- **Aceite:** configuração altera o modelo do papel/caso esperado sem editar
  lógica do fluxo; não há fallback silencioso ou credenciais no repositório.
- **Decisões humanas:** três níveis (`baixa`, `media`, `alta`) informados pelo
  PM em cada task; modelos `openai/...` do `docker/opencode.json` variando o
  esforço por nível; arquiteto como nova chamada bloqueante, na ordem PM →
  arquiteto → revisor do plano → desenvolvedor; configuração inválida bloqueia
  sem fallback; revisor final registrado como "não aplicado" até o E3.
- **Implementação:** matriz em `config/modelos.json` (o OpenCode descarta
  chaves desconhecidas do `opencode.json`), `load_models`, `max_level`,
  `architect_prompt` e `validate_architecture` em `scripts/run_e08.py`;
  `validModels` em `chat/lib/plan.mjs` e exibição no card; limite de segurança
  do Chat de 5 h 10 min. Regras e código `MODEL_CONFIG_INVALID` em
  `docs/m03-e09-falhas.md`. Testes em `tests/test_e2t3_models.py` e
  `chat/test/plan.test.mjs`. Variantes `#low`/`#high` e precedência de
  `--model` sobre `--agent` e `--session` comprovadas com o OpenCode v2.4.4.
- **Lacunas:** o desenvolvedor rodava uma vez para todas as tasks com o nível
  mais alto (resolvido no E3-T1: nível por task); o revisor final usa o
  modelo do `docker/opencode.json` até o E3; a imagem usa o OpenCode v2.4.3 e
  a precedência foi comprovada na v2.4.4; o formato do modelo é validado, mas
  um modelo inexistente no provedor só falha na chamada real; a classificação
  de complexidade depende do julgamento do PM; o código `PLAN_REJECTED` mantém
  a mensagem da revisão do plano também quando o arquiteto bloqueia
  (diferenciado pelo prefixo "Arquiteto:" no motivo).

## E3 — Tasks sequenciais, revisão e acompanhamento

**Resultado:** cada task tem implementação, evidências e revisão independente;
o Chat acompanha o estado real e o fluxo para nos limites definidos.

### E3-T1 — Executar exclusivamente a task atual

- **Objetivo:** garantir ordem e escopo por task.
- **Investigar:** executor, `chat/lib/execution.mjs`, eventos e store existentes.
- **Escopo:** fornecer ao desenvolvedor a demanda aprovada, a task atual e o
  contexto necessário; não implementar tasks futuras na mesma chamada.
- **Dependências:** E2 concluído.
- **Comportamento:** a próxima task só começa após a atual cumprir seus gates;
  bloqueio ou falha impede as seguintes.
- **Falhas e testes:** uma task, várias tasks e falha intermediária. Registrar
  ordem das chamadas e verificar ausência de sobreposição e avanço indevido.
- **Aceite:** execução estritamente sequencial; contexto identifica demanda
  e task; não se marca conclusão apenas porque o desenvolvedor terminou.
- **Decisões humanas:** as 2 correções continuam globais por demanda
  (compartilhadas entre tasks e CI) até o E3-T3; sessão OpenCode nova por task,
  e a correção reutiliza a sessão da task; validações do host ao fim de cada
  task; um commit por task (`<título> (Tn)`) em PR único publicado após todas;
  falha do CI é corrigida como demanda (plano completo, sessão da última task);
  task sem alteração falha na implementação e gasta correção; validação real
  manual após o merge.
- **Implementação:** laço por task em `main`, `execute(previous, task)`,
  `container_prompt(..., task)` e `has_changes` (`git status` do workspace
  contra o último commit, sem regravar o índice) em `scripts/run_e08.py`;
  desenvolvedor e correção usam o nível da própria task, com 10 min por chamada;
  arquiteto, revisor final e correção do CI usam o nível mais alto. Relatórios
  privados nomeados por task e rodada (`tentativa-T2-1.json`, `ci-<n>`).
  `tasks_concluidas` no resultado. Chat: campo `task` no progresso, no resumo
  (`execução:<task>`), no cartão, na exportação e nos modelos (até 10 itens);
  limite de segurança de 6 h 20 min (pior caso ~356 min com validações por
  task). Testes em `tests/test_e3t1_tasks.py` e `chat/test/tasks.test.mjs`.
- **Lacunas:** a restrição à task atual depende do prompt; antecipar tasks
  futuras não é bloqueado, mas aparece no commit da task. A task é registrada
  antes da revisão independente (E3-T2). A correção do CI tem 10 min para o
  plano inteiro. Uma decisão necessária na T2 em diante perde os commits locais
  das tasks anteriores (retomada fora do escopo); o mesmo vale para falha
  esgotada numa task posterior: nada é publicado. Cada task repete as
  validações do host (~até 40 min).
- **Validação real:** demanda de demonstração com 2 tasks (PR #88, fechado
  sem merge): commits `(T1)` e `(T2)` em ordem, T1 sem antecipar a T2, só os
  arquivos do escopo alterados e CI aprovado. Comprova o fluxo em um caso
  simples; não cobre falha intermediária real nem correção.

### E3-T2 — Acionar e acompanhar o revisor independente

- **Objetivo:** tornar a revisão um gate controlado pelo sistema.
- **Escopo:** chamada independente da implementação, com demanda, task, diff e
  evidências pertinentes. Reutilizar recursos existentes de agentes.
- **Dependências:** E3-T1.
- **Comportamento:** acompanhar a chamada até resultado ou falha; parecer
  ausente, incompleto ou inconclusivo não equivale a aprovação. Achados devem
  indicar problema concreto; não exigir trabalho fora do escopo aprovado.
- **Falhas e testes:** aprovação, aprovação com ressalvas não bloqueantes,
  bloqueio concreto, saída inválida, indisponibilidade e ausência de parecer.
- **Aceite:** task só conclui com validações pertinentes e parecer suficiente;
  aprovação não é inferida do silêncio nem do relato do desenvolvedor.
- **Decisões humanas:** BLOQUEADO gasta uma das 2 correções globais (mesma sessão
  da task) até o E3-T3; o desenvolvedor deixa de chamar o `code-reviewer`; 10 min
  por revisão com limite de segurança recalculado; modelo `final_reviewer` no
  nível da task (nível máximo na correção do CI).
- **Implementação:** em `scripts/run_e08.py`, após `apply_validations` com
  sucesso, `review_task` chama o `code-reviewer` via `run_planning_agent`
  (sessão própria, workspace somente leitura, `parecer-<Tn|ci>-<rodada>.json`
  preservado no arquivo privado). O prompt leva demanda, plano, task, evidências
  do host e diff serializados como dados. `review_diff` usa índice temporário
  (arquivos novos incluídos, índice do repo intacto) e `--text --no-textconv
  --no-ext-diff`. O diff é cortado em bytes UTF-8 até o prompt caber no argv
  (120 KiB), com aviso para ler o workspace. `validate_code_review` exige parecer
  conhecido, motivo e até 10 achados, obrigatórios em BLOQUEADO/INCONCLUSIVO.
  APROVADO e APROVADO_COM_RESSALVAS concluem; BLOQUEADO e INCONCLUSIVO viram
  falha na etapa "revisão" e gastam correção; parecer ausente ou inválido
  (`OPENCODE_REPORT_INVALID`), timeout e erro encerram sem gastar correção. Se o
  desenvolvedor criar `.pandorinha-saida` (reservado), a task falha antes das
  validações. Chat: `revisor_final` com `aplicado: true`, `task` e `rodada`
  (formato antigo aceito), até 15 modelos; limite de segurança de 7 h 30 min
  (pior caso ~416 min + 15 limpezas de 70 s). Testes em
  `tests/test_e3t2_review.py` e `chat/test/plan.test.mjs`.
- **Lacunas:** a qualidade do parecer depende do modelo; um revisor rígido demais
  pode gastar correções. INCONCLUSIVO gasta correção como BLOQUEADO. A revisão
  acrescenta até ~1 h ao pior caso. A proibição de o desenvolvedor chamar o
  `code-reviewer` depende do prompt: na validação real o cartão observou uma chamada
  a esse subagente na T2; o gate não é afetado (só o parecer do host conclui), mas há custo de
  tempo e tokens. Bloqueio por permissão fica fora do escopo. O workspace do
  revisor não tem Git: o escopo é avaliado pelo diff do host, sem inventário próprio.
- **Validação real:** demanda de demonstração com 2 tasks sequenciais (PR #91,
  fechado sem merge): pareceres do host `parecer-T1-0` e `parecer-T2-0` APROVADO,
  com motivo e sem achados, citando diff e evidências; `Revisor final T1/T2
  (baixa)` aplicado no cartão; 0 correções; commits `(T1)` e `(T2)`, só os 3
  arquivos do escopo e CI aprovado. Uma tentativa anterior (cartão) parou no planejamento:
  a demanda dizia "etapas independentes" no mesmo arquivo e o revisor do plano
  rejeitou a dependência ausente (gate do E2 correto). Não cobre BLOQUEADO,
  parecer inválido nem timeout reais.

### E3-T3 — Aplicar uma correção por task e revalidar

- **Objetivo:** limitar tentativas sem mascarar falhas.
- **Dependências:** E3-T2 e decisão humana sobre o teto por demanda. Antes de
  implementar, registrar como o teto escolhido interage com o limite por task.
- **Escopo:** consolidar achados concretos da implementação, revisão ou testes
  em uma rodada corretiva da task. Não reutilizar inadvertidamente as duas
  correções globais atuais como se fossem a nova decisão.
- **Comportamento:** primeira reprovação corrigível permite uma correção;
  repetir testes pertinentes e revisão independente. Segunda reprovação para.
  Falha operacional segue E1-T3 sem gastar uma correção.
- **Falhas e testes:** aprovação inicial, correção aprovada, nova reprovação,
  falha operacional e múltiplas tasks com contadores independentes. Após decisão,
  testar também o limite agregado e sua interação com esses contadores.
- **Aceite:** no máximo uma chamada corretiva por task; nenhuma próxima task
  após parada; tentativas, resultados e motivo disponível ficam registrados.
- **Decisões humanas:** cada task tem no máximo 1 correção e as tasks da demanda
  somam no máximo 2 (teto agregado): uma task que reprova com o teto esgotado
  para sem correção. O CI tem 1 correção própria (demanda inteira), fora desse
  teto; nova falha do CI para. BLOQUEADO, INCONCLUSIVO e falha de implementação
  ou validação gastam correção; falha operacional não. Validação real manual após
  o merge com demanda simples; a correção fica coberta pelos testes simulados.
- **Implementação:** `correct_until_ready(execute, initial, limit)` devolve
  `correcoes` usadas; constantes `TASK_CORRECTION_LIMIT = 1`,
  `DEMAND_TASK_CORRECTION_LIMIT = 2` e `CI_CORRECTION_LIMIT = 1` em
  `scripts/run_e08.py`. O resultado ganha `correcoes` por task e `ci`;
  `rodadas_correcao` segue como total (até 3) e numera relatórios e pareceres.
  O motivo da parada distingue a task reprovada após a correção, o teto da
  demanda e o limite do CI. Chat: rodada até 3, até 17 modelos e limite de
  segurança de 8 h 45 min (pior caso ~491 min + 17 limpezas de 70 s); cartões
  com o texto de 7 h 30 min continuam válidos. Testes em
  `tests/test_e3t3_corrections.py` e `chat/test/corrections.test.mjs`; testes
  anteriores que fixavam 2 correções por task ou no CI foram ajustados à política.
- **Primeira validação real (sem PR):** na T2 o revisor deu INCONCLUSIVO por não
  conseguir provar o critério "nenhum outro arquivo alterado" sem Git; a única
  correção da T2 foi gasta e o desenvolvedor pediu decisão pelo mesmo motivo; nada
  publicado (comportamento da política correto). Ajuste: os prompts do revisor e do
  desenvolvedor declaram que o diff do host contra o último commit é o inventário
  completo (arquivos novos, alterados e removidos) quando não foi cortado (diff
  cortado é declarado incompleto, sem provar o escopo) e que o escopo de arquivos é
  avaliado pelo revisor do host; `correcoes` passa a contar a correção ao ser gasta, inclusive
  quando a task para por decisão ou falha operacional
  (`tests/test_e3t3_scope_inventory.py`). A aceitação do inventário ainda depende do modelo.
- **Lacunas:** `correcoes` passou a ser exibido por task no E3-T4 (contado pelos
  eventos de correção). As instruções do
  contêiner em `AGENTS.md` e `docs/m03-e08-fluxo.md` foram atualizadas para a
  política do E3-T3 (PR #96); docs históricos mantêm o texto da época. Diff cortado tende a INCONCLUSIVO no escopo
  de arquivos; enviar a lista `--name-status` à parte só se ocorrer na prática.
- **Validação real:** demanda de demonstração com 2 tasks dependentes no mesmo
  arquivo. Primeira tentativa (`0ae6823a`, sem PR): INCONCLUSIVO na T2 gastou a
  única correção da task e a correção parou em decisão necessária, sem publicar
  (ajuste no PR #94). Segunda tentativa (`572b6cf5`, PR #95, fechado sem merge):
  pareceres `parecer-T1-0` e `parecer-T2-0` APROVADO avaliando o escopo pelo diff;
  `correcoes` `{"T1": 0, "T2": 0}`, 0 rodadas e nenhuma falha; commits `(T1)` e
  `(T2)`, só `docs/demo/e3t3-validacao.md` e CI aprovado. Comprova o caminho de
  sucesso; a correção real só foi exercitada até a parada por decisão (repetição
  de validações e revisão após correção, teto da demanda e correção do CI seguem
  cobertos pelos testes simulados).

### E3-T4 — Mostrar tasks, etapas e erros no Chat

- **Objetivo:** acompanhar a execução sem inventar progresso.
- **Escopo:** reutilizar cartão, eventos e persistência; uma única fonte de
  estado. Exibir lista ordenada, task atual, etapa, correção e erro observado.
- **Dependências:** E3-T3.
- **Estados mínimos:** pendente, em andamento, em revisão, em correção,
  concluída e falhou. Documentar os eventos que autorizam as transições.
- **Comportamento:** interrompida por falha operacional não se confunde com
  reprovação de código; causa desconhecida e encerramento não confirmado são
  explícitos. Não exibir uma task como concluída enquanto falta revisão.
- **Falhas e testes:** eventos repetidos, atualização atrasada, falha durante
  revisão e recarga da página. A visualização não deve duplicar tasks nem
  disparar nova execução por recarga.
- **Aceite:** estados correspondem aos registros, falhas permanecem visíveis e
  não existe segunda fonte conflitante de estado.
- **Desejável:** restaurar a visualização do estado persistido e apresentar
  duração quando observável; não prometer retomada automática de processos.
- **Decisões humanas:** o host emite o plano e a revisão por task no canal
  `PANDORINHA_EVENT` existente; duração por task fica fora do escopo.
- **Implementação:** `progress(..., **extra)` em `scripts/run_e08.py`:
  `planejamento concluída` leva `plano` (`id`, `titulo`); `revisão` (só `task`)
  iniciada, concluída (qualquer parecer válido) ou falhou (exceção do revisor);
  `execução`/`correção falhou` levam `causa` `reprovação` ou `operacional`
  (resultado com `codigo` ou exceção). Eventos em UTF-8 (`ensure_ascii=False`,
  `PYTHONIOENCODING=utf-8`): o pior caso do plano cabe nas 4096 posições da linha.
  No Chat, `progress()` valida os campos (inválido descarta só o campo; revisão
  sem task invalida o evento), o resumo aceita `revisão:T` (até 4 por etapa) e
  `correção:3`. `chat/lib/task-status.mjs` (`deriveTasks`) deriva a lista só de
  eventos e resultado e documenta as transições: pendente, em andamento, em
  revisão, em correção, concluída (só com revisão concluída após a última
  execução/correção; terminal) e falhou (reprovação, falha operacional ou causa
  desconhecida); task ativa ao fim vira "interrompida: decisão necessária" ou
  "interrompida, causa desconhecida", e encerramento não confirmado é rotulado.
  Correções contam eventos `correção iniciada`; o plano vem do evento, do
  resultado ou, em cartões antigos, dos ids observados (sem pendentes inventados).
  O cartão mostra a seção "Tasks" em texto puro. Testes em
  `tests/test_e3t4_task_events.py` e `chat/test/task-status.test.mjs`.
- **Lacunas:** falha no commit após revisão aprovada mantém a task exibida como
  concluída. A correção do CI (sem task) só aparece na linha do tempo. Export sem
  a lista de tasks. Task concluída exibe a última etapa registrada ("execução").
- **Validação real:** demanda de demonstração com 2 tasks dependentes no mesmo
  arquivo (`fffa3475`, PR #98, mergeado): pareceres `parecer-T1-0` e `parecer-T2-0`
  APROVADO, sem achados; commits `(T1)` e `(T2)`, só `docs/demo/e3t4-validacao.md`
  e CI aprovado. O cartão final mostrou a seção "Tasks" com T1 e T2 `concluída`,
  `correções: 0`, e a linha do tempo execução iniciada → revisão iniciada → revisão
  concluída → execução concluída por task, sem revisão duplicada; reexibido após o
  encerramento, manteve 2 tasks e não iniciou nova execução. Não comprovado na
  tela: `pendente` após o planejamento, `em revisão` com "Task atual" e recarga
  durante a revisão (cobertos só pelos testes simulados). Não cobre correção nem
  falha reais.

### E3-T5 — Registrar consumo disponível por agente e rodada

- **Objetivo:** permitir análise posterior sem estimativas inventadas.
- **Investigar:** dados efetivamente retornados pelo provedor/OpenCode e
  registros existentes de chamadas.
- **Escopo:** associar consumo disponível a demanda, task, papel/agente,
  modelo e rodada inicial, revisão ou correção. Não criar chamadas de medição.
- **Dependências:** E3-T4.
- **Comportamento:** registrar unidades e origem do dado; diferenciar ausência,
  valor zero e dado parcial. Custos só podem ser exibidos com base verificável.
- **Falhas e testes:** dados completos, parciais, ausentes e múltiplas rodadas;
  evitar contagem duplicada por repetição de evento.
- **Aceite:** consumo disponível é atribuível a agente e rodada; ausência não
  bloqueia a task nem aparece como zero. Não há promessa de redução de consumo.
- **Decisões humanas:** cobrir todos os papéis que passam por `run_opencode`;
  mostrar a seção "Consumo" no cartão; não exibir nem somar `cost` (o OpenCode
  retornou 0 em contas OAuth, com milhares de tokens: não é custo verificável);
  tokens por componente mais um total simples (entrada + saída + reasoning, sem
  cache), rotulado como soma calculada pelo Chat.
- **Evidência:** o `step_finish` do OpenCode (`--format json`), com `openai/` e
  `claude-agent/`, traz `part.id`, `part.tokens` (`input`, `output`, `reasoning`,
  `cache.read`, `cache.write`) e `part.cost`; não traz o modelo. Retomar a sessão
  (`--session`) emitiu só o `step_finish` novo, com `part.id` novo (caso simples,
  sem ferramentas). Não se sabe se `reasoning` já está incluído em `output`.
- **Implementação:** `run_opencode(..., consumo={papel, task, rodada})` soma os
  `step_finish` via `observer=` de `session_id_from_events` (`UsageMeter`) e emite
  um evento `consumo` por chamada (`emit_usage`, só com `PANDORINHA_CHAT_EVENTS=1`,
  linha de até 3800 bytes) depois do encerramento, inclusive em timeout, parada não
  confirmada, saída diferente de zero e linha inválida (`completo=false`). Sem
  `step_finish` não há evento (nunca zero); campo ausente ou inválido é `null`, e um
  `null` em qualquer passo torna a soma desse componente `null`. Dedup por
  `(sessionID, part.id)` em `ObservationContext.usage_seen` (execução inteira).
  Papéis e rodada: `pm`, `arquiteto`, `revisor_plano` (sem rodada), `desenvolvedor`
  (sem rodada: `correction_round` é global), `correcao` e `revisor_final` (rodada =
  `correction_round`); a correção do CI não tem task. No Chat, `chat/lib/consumo.mjs`
  (`usage` valida; `deriveConsumo` agrega por papel, task, rodada e modelo, sem somar
  modelos diferentes; total só com todas as chamadas completas) e a seção "Consumo"
  em texto puro. O evento não passa por `recordProgress` nem pelo `ObservationEmitter`;
  com o cartão cheio, consumo expulsa a observação mais antiga, nunca um progresso
  (sem observação, é descartado e `truncated` é marcado). `validateCard` descarta só
  o consumo inválido. Testes em `tests/test_e3t5_usage_events.py` e
  `chat/test/consumo.test.mjs`.
- **Lacunas:** o consumo de uma chamada em andamento se perde se o host morrer;
  falha de emissão é silenciosa; um Chat anterior ao E3-T5 trata cartão com consumo
  como corrompido (atualizar Chat e host juntos); sem `observation_context` não há
  dedup entre chamadas; não há migração nem export do consumo; passos múltiplos,
  ferramentas e timeout reais só foram cobertos com fluxo simulado.
- **Validação real:** demanda de demonstração com 2 tasks dependentes (execução
  `b5e5037c`, PR #102, de validação), sucesso com CI aprovado e 0 correções. O cartão
  mostrou a seção "Consumo" com 7 linhas na ordem PM, Arquiteto, Revisor do plano
  (sem task), Desenvolvedor T1, Revisor final T1, Desenvolvedor T2 e Revisor final T2,
  com os modelos de "Modelos por papel". Cada linha trouxe entrada, saída, reasoning,
  cache lido e cache escrito como números, passos (2 a 8) e total rotulado; as 7 somas
  conferem (entrada + saída + reasoning). Sem custo, `undefined`, "parcial" ou "n/d", e
  sem linhas de consumo na linha do tempo; Tasks e Etapas seguiram como no E3-T4.
  Dados reais do contêiner (`openai/`): `cache escrito` veio `0` informado (não `n/d`)
  em todas as chamadas, `cache lido` veio preenchido e a entrada parece excluir o
  cache, então o total sem cache não representa o volume lido. Não resolvido: se
  `reasoning` já está incluído em `output` (o total pode contá-lo duas vezes). Não
  comprovado na tela: linha de correção e retomada de sessão (sem reprovação),
  recarga da página e exclusão do consumo no export (cobertos só pelos testes
  simulados). Não cobre timeout nem falha reais.

## E4 — Comprovação e entrega

**Resultado:** evidências demonstram a jornada e seus limites até PR com CI,
sem confundir teste simulado com aceite humano.

### E4-T1 — Cobrir os fluxos integrados

- **Objetivo:** provar interações entre PM, executor, revisão e Chat.
- **Dependências:** E3 concluído.
- **Escopo:** testes com agentes simulados, sem chamadas reais ao provedor.
- **Cenários:** demanda sem aprovação; plano inválido; uma task; múltiplas
  tasks; correção aprovada; segunda reprovação; infraestrutura indisponível;
  timeout; revisão ausente; erro sem causa comprovada; métricas indisponíveis.
- **Comportamento:** verificar ordem, entradas e chamadas feitas ou evitadas,
  contadores, estados persistidos e ausência de publicação em fluxo reprovado.
- **Falhas e testes:** exercitar integração real dos componentes locais, não
  somente mocks isolados que assumam o comportamento a comprovar.
- **Aceite:** todos os cenários têm asserções de resultado e de ausência de
  avanço indevido; nenhum teste é enfraquecido para aceitar comportamento errado.
- **Implementação:** `tests/e4t1_driver.py` roda o `main()` real de `scripts/run_e08.py`
  com fakes só nas bordas externas: `prepare_base`, `install_base`,
  `check_infrastructure`, `verify_session`, `stop_opencode_container`, `run_validations`
  (os gates reais de hash e pacote seguem ativos) e `opencode_command`, trocado por um
  cliente OpenCode falso (o próprio driver, em modo `agent`) que emite JSONL e grava
  plano, pareceres e relatório. Ficam reais `run_opencode`, `UsageMeter`, `progress`,
  planejamento, revisão, relatórios privados, git e commits num `ROOT` temporário, `gh`
  falso no `PATH` e publicador de teste. Roteiro por JSON (`E4T1_SCRIPT`), log de
  chamadas em `E4T1_STATE`. `tests/test_e4t1_integration.py` confere resultado, ordem
  das chamadas, correções, consumo e ausência de publicação; `chat/test/e4t1-integration.test.mjs`
  inicia esse processo pelo `createExecution` real com store em disco, lê o cartão
  pelos eventos reais, deriva tasks e consumo e reexibe o cartão sem novo `spawn`.
  Cenários: sem aprovação (só Chat, zero `spawn`), plano inválido, uma task, múltiplas
  tasks, correção aprovada, segunda reprovação, infraestrutura indisponível (só host),
  timeout com consumo parcial, revisão ausente e inválida (só host), erro sem causa
  comprovada (saída diferente de zero do desenvolvedor e do PM) e métricas indisponíveis.
  Sem mudança de código de produção e sem alterar testes existentes. Sanidade: com
  `TASK_CORRECTION_LIMIT = 2` temporário, o teste de segunda reprovação falha.
- **Lacunas:** Docker, OpenCode, rede e GitHub continuam simulados; correção do CI e
  falha de CI (E4-T2), push e PR real não são exercitados; "causa desconhecida" no
  Chat é verificada com eventos sintéticos (a morte do processo sem evento final
  não é reproduzida); testes simulados não substituem o aceite humano (E4-T3).

### E4-T2 — Validar gates, publicação e acompanhamento do CI

- **Objetivo:** entregar o resultado somente após os gates obrigatórios.
- **Investigar:** publicador existente e `.github/workflows/ci.yml`.
- **Dependências:** E4-T1.
- **Escopo:** executar testes Python, `npm ci`, testes do Chat e build conforme
  CI vigente; publicar PR e acompanhar checks até resultado verificável.
  Reutilizar publicação e separação de credenciais existentes.
- **Comportamento:** gate local reprovado impede publicação como entrega aceita;
  CI pendente ou falho não é sucesso. Chat fornece URL e estado real do PR/CI.
- **Falhas e testes:** publicação falha, checks pendentes e checks reprovados,
  usando simulações nos testes; confirmar checks reais do PR de entrega.
- **Aceite:** gates e CI aprovados; PR publicado com resultado rastreável.
  Não executar merge automático nem afirmar revisão humana já realizada.
- **Implementação:** `resultado.json` ganhou `ci` (`aprovado`, `pendente`, `reprovado`,
  `nao_confirmado`), gravado por `scripts/run_e08.py` a partir da exceção real de
  `wait_checks`; o Chat valida o campo por lista fechada e o cartão mostra
  `CI: aprovado|pendente|reprovado|não confirmado` (`aprovado` só com sucesso). O check
  obrigatório virou `REQUIRED_CHECK`, e um teste confere que é o job único de `ci.yml`
  (renomeá-lo sem atualizar a constante reprova o CI). `tests/e4t1_driver.py` ganhou `gh`
  programável e publicador de teste que empurra a um remoto Git local;
  `tests/test_e4t1_integration.py` cobre pendente→aprovado, reprovado→correção→aprovado,
  segunda reprovação (sem nova correção), pendência até o prazo, resposta ambígua, falha
  de publicação (sem PR, sem consulta ao CI) e gate local reprovado (sem publicação).
  Sanidade: com `CI_CORRECTION_LIMIT = 2` temporário, o teste da segunda reprovação falha.
- **Lacunas:** GitHub, Docker e OpenCode seguem simulados nos testes; a falha real de CI
  não foi provocada (decisão: só simulação).
- **Validação real:** PR #105 (entrega deste próprio E4-T2, aberto manualmente com
  `gh pr create`, não pelo `run_e08.py`). `gh pr checks 105` no commit `955ed28` (squash `7696be1` na `main`): job
  `test` em `pass` duas vezes (execuções de `push` e de `pull_request`, 41 s e 49 s) e
  GitGuardian em `pass`. Os gates locais equivalentes ao CI (`unittest`, `npm ci`,
  `npm test`, `npm run build`) passaram antes da publicação. Não comprovado em
  ambiente real: `wait_checks` e o cartão do Chat contra um PR criado pelo fluxo
  completo, e os estados pendente, reprovado e correção do CI (só simulados). Revisão e
  merge humanos pendentes.

### E4-T3 — Obter aceite funcional pelo Chat

- **Objetivo:** comprovar o MVP em demandas reais sem simular o aceite humano.
- **Dependências:** E4-T2.
- **Escopo:** pessoa responsável escolhe e valida uma demanda simples e outra
  com múltiplas tasks, observando aprovação única e execução até PR/CI.
- **Comportamento:** registrar evidências, intervenções, correções e limitações;
  tempo e consumo somente quando disponíveis. Não inventar demandas ou êxito.
- **Falhas e testes:** falha real permanece registrada; distinguir defeito,
  infraestrutura e causa desconhecida. Não repetir indefinidamente até obter
  um sucesso ocultando tentativas anteriores.
- **Aceite:** a pessoa confirma os dois fluxos no Chat; revisões e merges
  humanos dos PRs são acompanhados separadamente.

## Dependências e conclusão

Sequência principal: **E1 → E2 → E3 → E4**. Dentro de cada épico, seguir a
ordem das tasks e os bloqueios explicitados. A decisão sobre correções globais
foi tomada no E3-T3 (1 por task, teto de 2 nas tasks e 1 própria do CI).

O MVP tem aceite funcional quando os comportamentos e testes acima passam,
o PR tem CI aprovado e a pessoa valida os dois fluxos no Chat. Integração exige
revisão e merge humanos confirmados. PR aberto, revisão pendente ou CI pendente
não significam integração concluída.

Riscos a acompanhar: disponibilidade de infraestrutura e provedor, qualidade
do plano do PM, evidência insuficiente de revisão, inconsistência de eventos,
processos cujo encerramento não foi confirmado e consumo indisponível. Relatar
limitações sem extrapolar as evidências para uma garantia geral de autonomia.

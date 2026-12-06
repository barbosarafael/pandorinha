# E4-T3 — Aceite funcional pelo Chat

Registro de evidências do aceite humano do MVP. Este documento **não** afirma êxito:
cada campo é preenchido somente com o que a pessoa responsável observou. Campos
`pendente` não foram executados. Testes simulados (E4-T1, E4-T2) não substituem este aceite.

## Regras da validação

- Pessoa responsável executa os fluxos no Chat e aprova cada demanda uma única vez.
- Ordem: demanda A, depois demanda B.
- Falha real é registrada e encerra aquela tentativa. Nova tentativa entra como
  tentativa 2, sem substituir nem ocultar a anterior.
- Classificação de falha: `defeito`, `infraestrutura` ou `causa desconhecida`
  (sem evidência, não inventar causa).
- Tempo e consumo só quando disponíveis; indisponível não equivale a zero.
- Os PRs das demandas **não serão mergeados** (demandas de teste). Revisão e merge
  humanos ficam fora desta task; integração não é afirmada.

## Demandas

| Id | Demanda | Tasks esperadas |
| --- | --- | --- |
| A | Em `scripts/check_file_references.py`, cada `FILE_NOT_FOUND` passa a indicar também a localização no JSON (chave/índice) onde a referência ausente aparece, com teste em `tests/test_e06_file_references.py`. (Versão inicial, "listar arquivos faltantes", descartada: já existia.) | 1 |
| B | Mostrar no cartão de execução do Chat o tempo decorrido de cada task, com "indisponível" quando não houver dados, e incluí-lo no export. Hoje só existe o tempo total (`elapsedMs`); os eventos de etapa não têm timestamp. | 3 (esperado) |

## Checklist de aceite por fluxo

Marcado somente pela pessoa responsável.

| Critério | A | B |
| --- | --- | --- |
| Aprovação única (nenhuma aprovação de task técnica) | pendente | pendente |
| Estados e tasks corretos no cartão do Chat | pendente | pendente |
| PR criado pelo fluxo (`run_e08.py`), não manualmente | pendente | pendente |
| CI do PR aprovado | pendente | pendente |
| Pessoa confirma o fluxo no Chat | pendente | pendente |

## Tentativas

Uma linha por tentativa; não apagar tentativas anteriores.

| Demanda | Tentativa | Data/hora | Aprovação única | Tasks | Correções | Intervenções humanas | Tempo | Consumo | PR | CI | Resultado | Classificação |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 1 | 2026-12-06, encerrada 11:37:31 | a confirmar | 3 planejadas, contra 1 esperada (T1 falhou; T2 e T3 pendentes) | 0 | a confirmar | 3min 02s | PM 12789, arquiteto 12678, revisor do plano 11488, dev T1 27548 (entrada+saída+reasoning, sem cache; OpenCode) | não publicado | não observado | falha (`OPENCODE_EXECUTION_FAILED`, execução T1) | defeito (testes do E4-T1/E4-T2 não portáveis ao contêiner; ver abaixo) |
| B | 1 | pendente | pendente | pendente | pendente | pendente | pendente | pendente | pendente | pendente | pendente | pendente |

## Evidências e limitações

- Demanda A, tentativa 1 (UUID `91c14292-2696-4956-830b-8a884d0734ef`, branch
  `chat/demanda-91c14292-2696-4956-830b-8a884d0734ef`): plano do PM aprovado pelo
  arquiteto e pelo revisor do plano. T1 foi implementada, e a validação do desenvolvedor
  (`python -m unittest discover -s tests`, 319 testes) terminou com 9 falhas na
  integração de publicação, incluindo `Permission denied: 'gh'`. O desenvolvedor
  relatou impedimento de ambiente e encerrou; o host registrou falha operacional, sem
  correção. Nada foi publicado e o CI não foi observado.
  **Causa confirmada em leitura e reprodução isolada (sem provedor):** o contêiner de
  desenvolvimento e o gate do host (`run_validations`, que roda `unittest discover`) usam
  `--tmpfs /tmp:rw,nosuid,nodev`; o Docker aplica `noexec` por padrão a esse tmpfs
  (`/proc/mounts` mostrou `rw,nosuid,nodev,noexec`). O `gh` falso de `tests/e4t1_driver.py`
  é criado por `tempfile.mkdtemp` em `/tmp` e, nesse contêiner, executá-lo retorna
  `Permission denied` (exit 126); com `exec` no tmpfs, o mesmo script roda. Portanto os
  testes do E4-T1/E4-T2 não passam no contêiner do E08, e o gate do host reprovaria
  qualquer demanda pelo mesmo motivo. **Classificação: defeito** (nos nossos testes, não
  no ambiente nem no desenvolvedor). Correção: `tests/e4t1_driver.py` passou a rodar o
  `gh` falso pelo interpretador. Com ela, `unittest discover -s tests` no contêiner, com as
  flags do gate, passou: 319 testes, OK, em 301 s (antes: 9 falhas, mesmos 319 testes).
  Isso mostra que a causa cobria as falhas, sem reconstituir uma a uma. As demais etapas
  do gate (`npm ci`, `npm test`, build) não foram tocadas pela correção.
- Observações: o plano teve 3 tasks para uma demanda esperada em 1 task; o PM
  decompôs mais do que o esperado.
- Evidências da demanda B (links dos PRs, `gh pr checks`, observações do cartão): pendente.
- Limitações observadas: pendente.
- Revisão e merge humanos dos PRs A e B: não realizados; fora do escopo.

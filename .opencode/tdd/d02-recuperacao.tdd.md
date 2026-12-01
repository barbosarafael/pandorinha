# D02 — Recuperação e validação

## Origem e jornadas

Recuperação dos patches da execução D02 e proposta aprovada na conversa:
preparar uma demanda clara, esclarecer uma demanda ambígua e invalidar
rascunhos quando o contexto muda, preservando o isolamento.

## Evidências TDD

| Garantia | Teste | RED | GREEN |
| --- | --- | --- | --- |
| Sessão isolada e limpeza em sucesso, falha e timeout | `chat/test/demand-session.test.mjs` | Módulo ausente, `4ff4d65` | 3 testes passaram em `63f821a` |
| Timeout na conexão não envia prompt tardio | mesmo arquivo | Falha `true !== false`, `b996c44` | 4 testes passaram em `c273e27` |
| Alteração de contexto invalida o rascunho | mesmo arquivo e navegador | Comportamento recuperado não invalidava as alterações | Teste automatizado e teste do navegador passaram |

## Validação sequencial

Em cópia isolada no contêiner `pandorinha-e05:local`, com `--pids-limit 256`,
memória de 2 GiB, filesystem raiz somente leitura e `CIRCLE_NODE_TOTAL=2`:

- `npm ci --ignore-scripts`: passou; auditoria indicou zero vulnerabilidades.
- `npm run build`: passou, com **1 worker** confirmado na saída.
- `node ./node_modules/typescript/bin/tsc --noEmit`: passou.
- `node --experimental-test-coverage --test test/*.test.mjs`: 15 testes passaram;
  cobertura agregada de linhas 97,18%, incluindo arquivos de teste.
- `python3 -m unittest discover -s tests`: 26 testes passaram.
- `/api/demand`, com o modelo existente `openai/gpt-6.1-terra` e conversas
  sintéticas: demanda clara retornou texto consolidado; demanda contraditória
  retornou perguntas e nenhuma demanda. Ambas retornaram HTTP 200. A listagem
  confirmou zero sessões temporárias restantes após esses casos.
- Em Chromium headless, com respostas HTTP simuladas e sem executar demanda,
  mudar o início ou editar a mensagem pendente removeu o rascunho. Esse teste
  de interface foi executado no host em localhost; as demais validações acima
  ocorreram no contêiner.

O teste de falha e timeout usa um cliente simulado. Não comprova remoção quando
o próprio serviço OpenCode está inacessível ou encerra inesperadamente. Não foi
executada uma nova demanda E08, nem há teste automatizado completo de navegador
para a aprovação e publicação.

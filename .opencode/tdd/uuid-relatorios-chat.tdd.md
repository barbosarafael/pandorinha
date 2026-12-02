# UUID dos relatórios no Chat — evidência TDD

Jornada derivada da demanda: identificar e copiar o UUID da execução para
localizar relatórios privados no host, sem apresentar seu conteúdo no Chat.

| Garantia | Evidência |
| --- | --- |
| O UUID exibido no estado é o sufixo da branch enviada ao E08 e permanece após o encerramento | `chat/test/execution.test.mjs` |
| O cartão mostra o UUID, oferece cópia do mesmo valor e não inclui nome de relatório | `chat/test/execution-card.test.mjs` |
| Sessões diferentes não recebem o estado da execução e dados livres continuam filtrados | `chat/test/execution.test.mjs` |

RED: `node --test test/execution.test.mjs test/execution-card.test.mjs`
falhou nos dois novos testes porque o UUID não era exposto nem exibido.
GREEN: o mesmo comando passou nos 9 testes após a implementação.

Cobertura focal: `node --experimental-test-coverage --test
test/execution.test.mjs test/execution-card.test.mjs` passou; relatório agregado
de linhas 96,86%, branches 93,28% e funções 92,16% (inclui arquivos de teste).
O componente teve 100% de linhas e funções e 92,50% de branches; o módulo de
execução teve 89,32% de linhas, 86,67% de branches e 60% de funções.
Não há teste automatizado de navegador ou de falha da permissão de clipboard;
nessa falha o UUID permanece selecionável para cópia manual.

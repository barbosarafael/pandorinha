# Contador de correções no Chat — evidências TDD

Jornada derivada da demanda: acompanhar rodadas iniciadas durante a execução e consultar o total oficial após seu encerramento, sem inventar informações ausentes.

| Garantia | Teste | Resultado |
| --- | --- | --- |
| Rodadas iniciadas distintas são contadas durante a execução; ausência de eventos permanece desconhecida. | `chat/test/execution-card.test.mjs` | PASS |
| Encerramento usa o total oficial, inclusive zero; sem total, permanece desconhecido. | `chat/test/execution-card.test.mjs` | PASS |

- RED: `node --test test/execution-card.test.mjs` falhou no novo teste porque o cartão exibia `desconhecido` após o início da primeira rodada.
- GREEN: o mesmo comando passou com 6 testes após a implementação.
- Cobertura direcionada: `node --experimental-test-coverage --test test/execution-card.test.mjs` passou; componente com 100% de linhas e funções e 93,48% de ramificações. Não foi executado teste E2E em navegador.
- Demais verificações locais: `python3 -m unittest discover -s tests` (57 testes), `npm test` (37 testes), `npx tsc --noEmit` e `npm run build` passaram.

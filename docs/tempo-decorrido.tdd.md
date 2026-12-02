# Evidência TDD: tempo decorrido

- Jornada: visualizar no cartão da execução os minutos e segundos decorridos.
- Sem plano fornecido; os casos derivam da demanda.
- RED: `node --test test/execution-card.test.mjs`, em `chat/`, executou o novo teste e falhou em `0ms`, pois o cartão ainda apresentava apenas segundos.
- GREEN: o mesmo comando passou os 7 testes após a alteração.

| Garantia | Teste | Tipo | Resultado |
| --- | --- | --- | --- |
| Formato `Xmin YYs`, exemplos solicitados, limites de minuto, truncamento de milissegundos e duração acima de uma hora | `chat/test/execution-card.test.mjs` | Renderização de componente | PASS |

Não foi medida cobertura: não há requisito específico para esta alteração.

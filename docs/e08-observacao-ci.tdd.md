# E08 — observação de CI: evidência TDD

As jornadas foram derivadas da demanda: uma consulta inconclusiva preserva o PR
e o orçamento; apenas um check com falha confirmada inicia uma correção; sucesso
exige checks confirmados; o limite de duas correções permanece.

| Garantia | Teste | Evidência |
| --- | --- | --- |
| Pendência, ausência, erro, CLI indisponível e resposta ambígua não iniciam correção nem perdem o PR | `tests/test_e08_ci_observation.py` | RED: sete falhas no comportamento anterior; GREEN: cinco testes passaram |
| Falha confirmada pode iniciar correção e permanece limitada a duas | `tests/test_e08_ci_observation.py` | GREEN: `python3 -m unittest discover -s tests -p test_e08_ci_observation.py` |
| O Chat apresenta mensagem fixa para consulta inconclusiva, sem expor saída livre | `chat/test/execution.test.mjs` | RED: mensagem genérica; GREEN: `node --test test/execution.test.mjs`, sete testes passaram |
| Uma consulta travada e consultas lentas respeitam o prazo comum de cinco minutos | `tests/test_e08_flow.py` | RED: `TimeoutExpired` não tratado; GREEN: `python3 -m unittest discover -s tests -p test_e08_flow.py` |

As consultas e publicações dos testes são simuladas; elas não comprovam a
disponibilidade futura do GitHub. Cobertura percentual não foi medida.

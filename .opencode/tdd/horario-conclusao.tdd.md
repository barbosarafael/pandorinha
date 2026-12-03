# Horário de conclusão — evidências TDD

Jornada derivada da demanda: consultar o instante local de encerramento de uma
execução, inclusive após recarregar, sem atribuir horários a históricos.

| Garantia | Teste | Evidência |
| --- | --- | --- |
| Instante observado persiste para sucesso e falha, inclusive em armazenamento real; registros antigos não ganham data. | `chat/test/execution-persistence.test.mjs` | RED: campo ausente; GREEN: testes direcionados passaram. |
| Datas válidas são formatadas no fuso local, com segundos, e não aparecem na renderização inicial do servidor. | `chat/test/execution-card.test.mjs` | RED: formatador ausente; GREEN: testes direcionados passaram em UTC e America/Sao_Paulo. |

Comando RED e GREEN: `node --test test/execution-card.test.mjs test/execution-persistence.test.mjs`.
GREEN: 24 testes aprovados. Sem Git, não há checkpoints. A hidratação em
navegador não foi executada; a renderização inicial no servidor foi verificada.
Não há requisito de cobertura numérica para esta demanda.

Correção da concorrência: `node --test test/execution-requests.test.mjs`
falhou em RED por ausência do coordenador e passou em GREEN com três testes.
Eles verificam GET antigo ou durante POST, respostas de GET fora de ordem,
falha de POST e descarte de resposta após desmontagem.

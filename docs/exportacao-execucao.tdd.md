# Evidência TDD: exportação da execução

As jornadas derivam da demanda: baixar o resumo de sucesso ou falha, inclusive
após reinício, sem exportar informações livres ou logs. Uma execução recuperada
sem resultado permanece não confirmada.

- RED: `node --test test/execution-export.test.mjs`, em `chat/`, falhou porque
  o módulo de exportação ainda não existia.
- GREEN: o mesmo comando passou os quatro testes após a implementação.
- `python -m unittest discover -s tests`: 81 testes passaram.
- `npm test`: 72 testes passaram, incluindo exportação, privacidade,
  recuperação, download e regressão da exportação da conversa.
- `./node_modules/.bin/tsc --noEmit` e `npm run build`: passaram.

Os testes de download simulam o DOM; não houve verificação em navegador real.
Não foi medida cobertura percentual, pois não há requisito específico.
Sem Git, não há checkpoints nem diff disponíveis.

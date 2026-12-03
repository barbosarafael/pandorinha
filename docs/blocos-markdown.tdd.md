# Evidência TDD: blocos Markdown

As jornadas derivam da demanda: identificar a linguagem, realçar código e
copiar cada bloco, preservando os demais elementos Markdown.

- RED: `node --test test/markdown-code-block.test.mjs` executou seis testes e
  falhou nas funcionalidades ainda ausentes.
- Na primeira implementação, `node --test test/markdown-code-block.test.mjs test/markdown.test.mjs`
  passou seis de sete testes: a expectativa de LF divergia do valor CRLF do
  parser. Após corrigir a expectativa e compará-la com o nó Markdown,
  `node --test test/markdown-code-block.test.mjs` passou seis de seis testes.
- GREEN: `npm test` passou os 55 testes, incluindo os casos de bloco Markdown.
- `python3 -m unittest discover -s tests`: 74 testes passaram.
- `./node_modules/.bin/tsc --noEmit` e `npm run build`: passaram.

Não foi medida cobertura percentual. Não houve validação em navegador para
rolagem em telas estreitas ou uso real da área de transferência.

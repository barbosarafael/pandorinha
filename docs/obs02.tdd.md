# Evidência TDD: OBS02

As jornadas derivam da demanda: acompanhar observações normalizadas por
conversa, recuperar o último estado e exportar o acompanhamento sem dados
livres, preservando cartões antigos.

- RED: `node --test test/obs02.test.mjs` falhou porque o consumidor descartava
  observações e o estado persistido não as continha.
- GREEN: o mesmo comando passou os dois testes iniciais após a implementação.
- `npm test`: 76 testes passaram, incluindo contrato, limite, isolamento,
  persistência lenta, interface, exportação e regressões existentes.
- `python3 -m unittest discover -s tests`: 103 testes passaram.
- `./node_modules/.bin/tsc --noEmit` e `npm run build`: passaram.

Os testes de interface usam renderização estática; não houve validação em
navegador real nem medição de cobertura percentual. Sem Git não há checkpoints
ou diff disponíveis. Persistência sob falha de disco ou interrupção abrupta e
entrega de observações pelo produtor não são garantidas.

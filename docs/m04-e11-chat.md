# M04 E11 — Evidências do Chat

As jornadas foram derivadas da solicitação: enviar mensagens reais, receber
streaming, manter contexto e recuperar o histórico. O chat usa o serviço e
cliente OpenCode 2.4.3, com autenticação no servidor e acesso HTTP local.

- RED: `cd chat && npm test` falhou pela ausência de `lib/messages.mjs`.
  GREEN: o mesmo comando passou (1 teste): mensagens de usuário e texto do
  assistente são exibidos em ordem, sem conteúdo interno.
- RED da identidade: `python3 -m unittest discover -s tests -p
  test_e09_failure.py -v` falhou pela ausência da identidade corrigida. GREEN:
  o mesmo comando passou (2 testes). A identidade é a associada pelo GitHub ao
  proprietário no merge #14; o histórico anterior não foi alterado.
- `npm run build` gerou o build Next.js com verificação TypeScript.
- Serviço real: `GET /api/chat` criou a sessão; dois POSTs receberam deltas
  `PING`, sendo o segundo uma pergunta sobre a primeira resposta. Um novo GET
  retornou as duas mensagens e as duas respostas. O limite de página da API e
  sua regra para cursor foram corrigidos durante essa validação.
- Uma solicitação POST com `Origin` externo retornou 403.
- `python3 -m unittest discover -s tests -v`: 20 testes passaram.
- `npm audit --omit=dev`: nenhuma vulnerabilidade encontrada.

Não foi executado teste automatizado em navegador nem medida cobertura do
frontend. Os testes reais acima exercitam o endpoint Next.js e o OpenCode, não
comprovam renderização responsiva nem operações de agentes; E12 e E13 seguem
fora do escopo. O fluxo E08 não foi usado para implementar o E11 porque exigiria
publicar o próprio resultado em um PR separado; seu código e sua infraestrutura
foram preservados, exceto pela correção solicitada da identidade Git.

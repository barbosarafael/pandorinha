# M04 E12 — Assistente pessoal

O Pandorinha é o assistente de conversa e planejamento do usuário. Esclarece
dúvidas e pode consultar, pela ferramenta nativa `subagent`, `planner`,
`architect`, `tdd-guide` e `code-reviewer`, ou carregar as skills locais
`tdd-workflow` e `verification-loop`. Não executa demandas, comandos ou
edições: a execução pertence ao E13. A identidade é definida como instrução da
sessão OpenCode, sem criar um agente novo. O histórico E11 e a sessão existente
são mantidos.

Antes de cada mensagem, o servidor aplica permissões à sessão: negar por padrão,
permitir leitura e consultas selecionadas, negar acesso externo e arquivos
`.env`. As sessões filhas herdam as permissões no OpenCode 2.4.3; a política não
altera o fluxo E08 nem a configuração global. As permissões não são uma sandbox
contra plugins ou código hostil fora do controle de ferramentas.

## Evidências

Jornadas derivadas da solicitação: conversar e planejar, visualizar uma
delegação real no Chat, preservar contexto e impedir ações de escrita.

- TDD: `cd chat && npm test` falhou inicialmente por ausência dos recursos
  `agentFromToolCall`/`chatPermissions`, depois passou. Um segundo RED pela
  ausência de `trackDelegations` passou após implementação. A suíte final:
  quatro testes verdes, cobrindo histórico, delegação, regras e conclusão do
  streaming. `node --experimental-test-coverage --test test/*.test.mjs`:
  100% de linhas, funções e branches no módulo `messages.mjs`; isso não mede
  cobertura da interface ou da rota.
- Build: `npm run build` falhou inicialmente pela tipagem inferida das
  permissões; após uma rodada de correção da declaração, passou com TypeScript.
- No endpoint real do Chat, uma conversa solicitou ao `planner` um plano para
  rotina diária. O stream apresentou `{"agent":"planner"}`, texto inicial e
  depois a resposta do subagente. Um GET recuperou o nome do agente e o plano;
  no turno seguinte o assistente lembrou que havia consultado `planner`.
- Pela API nativa do OpenCode, verificou-se que a sessão filha do planner
  herdou as mesmas regras da sessão principal. Consultas à API de permissões
  retornaram `deny` para `edit`, `shell` e `execute` em ambas, sem executar
  comandos ou tentar gravar arquivos.
- `python3 -m unittest discover -s tests -v`: 20 testes passaram.

Não foi executado teste visual automatizado em navegador nem validação de todas
as skills. A verificação de permissões cobre as ações consultadas, não afirma
isolamento completo do processo ou segurança contra plugins. A conversa real
utilizou o serviço e o modelo já configurados no ambiente.

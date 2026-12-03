# OBS01 — observações de execução

O controlador E08 lê o stdout JSON por linha de `opencode run --standalone
--format json`. A mesma leitura continua responsável pela validação da sessão;
retomadas ainda usam `--session` e verificam a sessão previamente. A observação
não altera os gates nem determina sucesso, falha ou parecer.

Quando `PANDORINHA_CHAT_EVENTS=1`, o controlador pode emitir linhas adicionais
`PANDORINHA_EVENT` com JSON de `tipo: "observacao"` e `versao: 1`. Esses
registros não têm os campos `etapa` e `estado` de progresso E08 e são ignorados
pelo consumidor existente do Chat. Não há alteração de interface ou
persistência; portanto, esta saída não garante armazenamento ou exibição.

## Campos e fontes

* Para um evento `tool_use` com `part.type == "tool"`, ferramenta `shell` e
  `part.state.status == "completed"`, emite `atividade: "shell"` e
  `estado: "concluida"`. Isto descreve a chamada da ferramenta, não comprova
  sucesso do comando.
* Para a ferramenta `subagent`, com o mesmo estado e um nome de agente
  reconhecido no campo `part.state.input.agent`, emite `atividade: "subagent"`,
  `agente` e `estado: "chamada_concluida"`. Isso não comprova que o agente
  terminou seu trabalho, nem seu resultado ou parecer.
* Nomes permitidos são `planner`, `architect`, `code-reviewer`, `tdd-guide`,
  `explore` e `general`. Ferramentas, agentes, estados e eventos desconhecidos
  são ignorados. A ausência de observação não comprova ausência de atividade.
* Etapas e rodadas de correção já emitidas pelo `progress()` são declarações do
  controlador E08, distintas das observações da CLI. O normalizador não calcula
  durações nem associa chamadas a rodadas: não há evidência suficiente para
  inferi-las. Não emite texto, argumentos, saídas de ferramentas, identificadores
  de sessão, raciocínio, erros ou logs brutos.

O emissor usa uma fila de 128 itens e uma thread daemon. Fila cheia, falha de
emissão, bloqueio do consumidor ou término do processo podem causar perda de
observações. A fila não bloqueia a leitura dos eventos; não há garantia de
entrega, ordenação entre observações e progresso, nem recuperação posterior.
O progresso preexistente mantém seu comportamento próprio.

## Evidência local representativa

No ambiente restrito, com OpenCode `v2.4.3` e o modelo configurado pelo E08,
uma execução real solicitou uma chamada `shell` inofensiva. O stdout JSON foi
lido por `session_id_from_events` e encaminhado ao emissor implementado. A
execução terminou com código 0 e produziu apenas esta observação normalizada:

```json
{"tipo":"observacao","versao":1,"atividade":"shell","estado":"concluida"}
```

Uma inspeção separada da CLI observou `tool_use` de `subagent` com estado
`completed` e campo `input.agent`; isso não é evidência da conclusão do
subagente. A estrutura observada é específica da versão instalada e não é
garantia de disponibilidade em outras versões ou execuções. Esta demonstração
usa o controlador e a CLI diretamente dentro do contêiner atual, sem iniciar
Docker aninhado; não demonstra o fluxo completo de publicação ou CI remoto.

Os testes direcionados em `tests/test_obs01.py` cobrem filtragem, ausência de
conteúdo livre, falha do observador, sessão divergente e descarte por fila
cheia. A suíte E08 existente cobre continuidade e validação de sessão.

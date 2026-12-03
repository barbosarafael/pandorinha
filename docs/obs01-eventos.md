# OBS01 — observações de execução

O controlador E08 lê o stdout JSON por linha de `opencode run --standalone
--format json`. A mesma leitura continua responsável pela validação da sessão;
retomadas ainda usam `--session` e verificam a sessão previamente. A observação
não altera os gates nem determina sucesso, falha ou parecer.

Quando `PANDORINHA_CHAT_EVENTS=1`, o controlador pode emitir linhas adicionais
`PANDORINHA_EVENT` com JSON de `tipo: "observacao"` e `versao: 1`. Esses
registros não têm o campo `etapa` de progresso E08 e são ignorados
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
* `execucao_id`: UUID canônico da execução E08, o mesmo usado no arquivo privado
  de relatórios; não é o ID de sessão OpenCode. É `null` se indisponível.
* `atividade_id`: UUID gerado pelo controlador para cada observação aceita, ou
  `null` se não for possível gerá-lo. Repetições recebem IDs distintos; não
  identifica estavelmente a chamada original, não deduplica nem correlaciona
  estados da mesma chamada.
* `recebido_em`: horário UTC ISO 8601 com sufixo `Z`, capturado pelo host após
  receber a linha e antes de interpretá-la, ou `null` se indisponível. Não é o
  horário de ocorrência na CLI e não garante ordenação nem duração.
* `rodada`: inteiro não negativo conhecido pelo controlador na chamada OpenCode:
  `0` para execução inicial e `1`, `2` para correções; `null` se desconhecido.
  Diferentemente do progresso, a rodada inicial é explícita. A associação é ao
  contexto da chamada, não uma inferência temporal sobre a atividade.

Exemplo de correção (os quatro campos também existem quando seu valor é `null`):

```json
{"tipo":"observacao","versao":1,"atividade":"shell","estado":"concluida","execucao_id":"a5da0458-d485-48fe-92d0-49c83087120e","atividade_id":"1ee5e24c-3361-4ff2-b3ed-dcbd1c1ddf97","recebido_em":"2026-12-03T12:34:56Z","rodada":1}
```

Não são emitidos texto, argumentos, saídas de ferramentas, identificadores de
sessão, raciocínio, erros ou logs brutos. O leitor confere consistência entre
IDs de sessão no fluxo antes do callback; a comparação com a sessão solicitada
na retomada ocorre somente após a leitura. A versão 1 recebe campos aditivos;
não há evidência de compatibilidade com consumidores externos estritos.

O emissor usa uma fila de 128 itens e uma thread daemon. Fila cheia, falha de
emissão, bloqueio do consumidor ou término do processo podem causar perda de
observações. A fila não bloqueia a leitura dos eventos; não há garantia de
entrega, ordenação entre observações e progresso, nem recuperação posterior.
O progresso preexistente mantém seu comportamento próprio.

## Evidência local representativa

No ambiente restrito, com OpenCode `v2.4.3` e o modelo configurado pelo E08,
uma execução real solicitou uma chamada `shell` inofensiva. O stdout JSON foi
lido por `session_id_from_events` e encaminhado ao emissor implementado. A
execução terminou com código 0 e produziu esta observação normalizada antes da
adição dos campos de contexto descritos acima:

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

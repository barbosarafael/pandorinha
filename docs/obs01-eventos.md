# OBS01 — observações de execução

O controlador E08 lê o stdout JSON por linha de `opencode run --standalone
--format json`. A mesma leitura continua responsável pela validação da sessão;
retomadas ainda usam `--session` e verificam a sessão previamente. A observação
não altera os gates nem determina sucesso, falha ou parecer.

Quando `PANDORINHA_CHAT_EVENTS=1`, o controlador pode emitir linhas adicionais
`PANDORINHA_EVENT` com JSON de `tipo: "observacao"` e `versao: 1`. Esses
registros não têm o campo `etapa` de progresso E08. O Chat aceita observações
válidas, junto ao progresso, e tenta persistir o último cartão por conversa.
A emissão e a persistência não garantem armazenamento ou exibição.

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
* `atividade_id`: UUID opaco estável para uma chamada na mesma execução E08,
  inclusive entre rodadas; `null` se os identificadores ou a chave estiverem
  indisponíveis ou inválidos. É derivado de HMAC-SHA-256 com chave privada
  efêmera sobre a lista JSON compacta `(sessionID, part.messageID, part.id)`.
  Os primeiros 16 bytes recebem os bits de versão 4 e variante UUID; o valor
  não é um UUID aleatório. Não há correlação entre execuções ou reinícios.
  A estrutura foi verificada na implementação da CLI v2.4.3, não é uma
  garantia para outras versões. A sessão de `part` deve coincidir com a
  sessão de topo, caso contrário a observação é descartada.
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
IDs do fluxo e, na retomada, compara cada evento à sessão solicitada antes do
callback. Eventos válidos anteriores a uma divergência posterior não podem ser
retirados. O contrato permanece na versão 1.

## Consumo pelo Chat (OBS02)

O Chat mantém a ordem de chegada das linhas aceitas, não a ordem real de
ocorrência. Preserva os campos normalizados e descarta dados extras. Um
`execucao_id` conhecido deve coincidir com o ID do job do Chat; `null` é
aceito. Identidades de atividade conhecidas são deduplicadas por execução;
identidades desconhecidas não são deduplicadas. Observações são associadas
somente ao processo e à conversa que as receberam.

O cartão armazena no máximo 10.000 eventos. Ao atingir o limite, observações
adicionais são descartadas; progresso entra removendo a observação mais antiga
ou, se não houver, o progresso mais antigo. O truncamento é sinalizado no cartão
e no Markdown. Esse aviso não representa todas as perdas possíveis na origem.
O Chat deduplica no máximo 10.000 identidades em memória, em FIFO: uma identidade
evicta pode reaparecer e identidades nulas não são deduplicadas. O resumo limitado
registra as últimas transições, falhas e horário da última observação validada,
inclusive duplicada ou descartada. Cartões históricos v1 continuam legíveis; registros v1
novos com observações podem não ser legíveis por versões antigas do Chat.
Gravações por sessão são coalescidas: uma gravação em andamento pode ser seguida
pelo estado mais recente, inclusive final. Uma falha de disco é sinalizada e
interrupção abrupta pode impedir a gravação; a coordenação é por processo,
sem garantia para múltiplas instâncias. O limite é por job, não global entre
conversas.

O emissor usa uma fila de 128 itens e uma thread daemon. Fila cheia, falha de
emissão, bloqueio do consumidor ou término do processo podem causar perda de
observações. A fila não bloqueia a leitura dos eventos; não há garantia de
entrega, ordenação entre observações e progresso, nem recuperação posterior.
O progresso preexistente mantém seu comportamento próprio.

O controlador mantém no máximo 4.096 identidades opacas em memória por execução,
compartilhadas entre rodadas. Eventos com identidade repetida não são enfileirados;
com identidade desconhecida não é possível deduplicar. Ao atingir o limite, todas
as observações posteriores são descartadas sem interromper a execução. Um evento
só é marcado após entrar na fila: uma reentrega após fila cheia pode ser aceita,
mas uma falha posterior de escrita não garante recuperação ou entrega.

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

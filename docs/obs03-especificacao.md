# OBS03 — cartão de acompanhamento

O cartão apresenta o título aprovado quando disponível, situação textual, tempo
total decorrido e linha do tempo na ordem de chegada ao Chat, não da ocorrência.
Grupos consecutivos de entradas concluídas e chamadas shell por rodada são recolhíveis.
Uma chamada de agente concluída não demonstra conclusão do trabalho, sucesso ou
parecer. Eventos de correção mantêm sua rodada; falhas permanecem visíveis,
inclusive quando retidas apenas no resumo após truncamento.

Uma etapa só é destacada como atual quando o último progresso confiável diz
`iniciada` e a execução está ativa. Não se presume etapa pendente, travamento ou
atividade a partir da ausência de eventos. O resultado E08 validado é a fonte
do resultado, mas uma saída não zero impede confirmar sucesso. CI aprovado só é
afirmado quando o resultado validado informa sucesso em CI. PR e UUID são
contextuais, e o merge continua dependendo de revisão humana.

O tempo desde a última observação usa `recebido_em` do host. Duplicatas e eventos
descartados atualizam esse campo; timestamp nulo ou futuro é desconhecido. Ele
não é início nem duração de atividade, e a origem pode perder observações. Sem
resumo válido, o horário da última observação recebida é desconhecido, pois o
histórico não preserva necessariamente duplicatas.

## Retenção e snapshots

O máximo é 10.000 eventos por execução. Observações excedentes são descartadas
com indicação de truncamento; progresso sempre entra, removendo a observação mais
antiga ou, na ausência dela, o progresso mais antigo. O resumo contém último
progresso global, última transição e última falha para preparação, execução,
correção 1, correção 2, publicação e CI, e o timestamp da última observação
validada. Não armazena conteúdo livre de ferramentas.

A deduplicação mantém em memória no máximo 10.000 identidades, em FIFO, sem
renovar a posição de duplicatas; identidades esquecidas podem ser aceitas de
novo. Observações com identidade nula não são deduplicadas. A memória é local à
execução e não garante deduplicação na origem nem entre reinícios.

O snapshot permanece na versão 1; título e resumo são opcionais. Resumo inválido
é descartado sem invalidar o histórico e não comprova estado atual. Histórico
truncado sem resumo válido também não comprova atualidade. Uma execução
recuperada em andamento fica não confirmada, não é declarada concluída.
Persistência depende das garantias e limitações descritas em `obs01-eventos.md`.

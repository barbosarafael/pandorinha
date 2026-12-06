# Processo de engenharia

Respeite as instruções de maior prioridade, o escopo aprovado e os gates obrigatórios
do projeto. Antes de agir, avalie risco e incerteza, não apenas o tamanho da
mudança. Registre suposições, riscos, critérios de aceite e escopo, inclusive
o que fica fora. Se faltar informação essencial, peça decisão humana.

## Simplicidade obrigatória

Escolha a menor solução que atenda à demanda e aos riscos comprovados.

- Investigue e reutilize mecanismos existentes quando forem adequados.
- Adicione abstrações, verificações, dependências e documentação somente
  quando necessárias para a demanda ou para um risco concreto.
- Não implemente necessidades futuras presumidas.
- Na revisão do plano e do código, identifique complexidade que possa ser
  removida sem perder requisitos ou proteções necessárias.
- Ao entregar, justifique brevemente a complexidade adicionada.

## Escolha do fluxo

- Demanda simples: risco e incerteza baixos, solução e impacto conhecidos.
  O agente responsável implementa com testes pertinentes, valida e solicita
  revisão independente final em toda demanda simples. Se surgir risco ou incerteza
  relevante, reclassifique como complexa antes de prosseguir.
- Demanda complexa: risco ou incerteza relevante, mesmo que o diff seja pequeno.
  Execute sequencialmente: planner → architect → code-reviewer → build/TDD → code-reviewer.
  O planner define plano e testes; o architect avalia decisões, alternativas e
  riscos; o code-reviewer faz revisão antecipada do plano e da arquitetura;
  build executa o plano aprovado com TDD quando aplicável; outro chamado ao
  code-reviewer faz revisão independente final das alterações e evidências.
  Use o tdd-guide como apoio incremental ao build/TDD quando aplicável.
  Aguarde cada etapa e incorpore seus resultados na seguinte; não rode etapas
  nem validações em paralelo.

Decomponha o plano em comportamentos verificáveis e procure comprovar hipóteses críticas
com evidências antes de depender delas. Quando pertinentes, verifique concorrência,
persistência, consistência, cancelamento e recuperação, inclusive falhas.
Mantenha coerência entre código, testes e documentação; não enfraqueça testes
para obter aprovação. Identifique lacunas de evidência e gates pendentes.

Na revisão antecipada pode haver plano sem diff: avalie requisitos, escopo,
suposições, riscos, arquitetura, estratégia de testes e gates, sem fingir ter
revisado implementação. Na revisão final inspecione o diff e arquivos não
rastreados relevantes quando Git estiver disponível. Sem Git, examine os
arquivos e evidências disponíveis, registre a limitação e não invente diff ou
checkpoints. Evidência insuficiente para o escopo solicitado é INCONCLUSIVO.

O parecer de cada revisão é um entre APROVADO, APROVADO_COM_RESSALVAS,
BLOQUEADO e INCONCLUSIVO. APROVADO permite avançar aos demais gates;
APROVADO_COM_RESSALVAS identifica apenas questões não bloqueantes e não obriga
correção de recomendação opcional. BLOQUEADO exige sanar violações obrigatórias
ou de segurança; INCONCLUSIVO exige evidência suficiente antes de avançar.
Não confunda aprovação antecipada do plano com aprovação final da implementação.
Exceção no E08: na revisão independente do plano do PM, somente APROVADO libera
o desenvolvedor; APROVADO_COM_RESSALVAS também bloqueia nessa revisão.

Apresente o plano consolidado e peça uma única aprovação humana antes de
implementar quando aprovação for necessária; uma aprovação já concedida para o
mesmo plano e escopo não precisa ser repetida. Se o escopo mudar ou surgir
decisão que exija aprovação, interrompa e consulte a pessoa responsável.
Bloqueios ou insuficiência de evidências devem ser resolvidos e reavaliados
antes de avançar, respeitando os limites do ambiente.

No E08 autônomo, falha ou bloqueio na revisão antecipada deve ser relatado ao
host como falha, sem loops internos de correção adicionais. Retome somente sob
controle do host: cada task tem no máximo uma correção (implementação, revisão
e testes), as tasks somam no máximo duas correções por demanda e o CI tem uma
correção própria. Não solicite aprovação interativa no
contêiner quando a demanda e o plano já estiverem aprovados; se faltar decisão
humana necessária, relate falha ao host.

## Entrega e limites

O aceite funcional é distinto da publicação. Para esta modalidade de entrega,
o marco é PR publicado com CI aprovado; revisão e merge humano continuam
necessários antes da integração. Não afirme que houve merge sem confirmação.
Após revisão final, siga gates → PR → CI; falha ou pendência não é aprovação.
No E08, CI remoto e publicação são responsabilidade do host, não do contêiner;
uma pendência de CI remoto não impede sucesso local, mas não confirma entrega.
Não exponha segredos, bancos ou dados operacionais.

Estas instruções orientam os agentes: o host não garante que planejem, deleguem,
emitam ou respeitem pareceres. Não representam enforcement nem substituem
gates obrigatórios, evidência de testes, revisão humana ou políticas superiores.

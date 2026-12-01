# M04 E13 — Execução integrada pelo Chat

O assistente continua sem acesso a shell ou edição. Após a conversa, o usuário
transcreve a demanda final em **Preparar execução**; o botão **Aprovar e
executar** é a única aprovação. O backend invoca `scripts/run_e08.py` com
argumentos fixos, demanda em arquivo temporário privado, branch gerada e base
`main`. O E08 mantém Docker isolado, credenciais separadas, no máximo duas
correções e publicação sem merge. Um bloqueio impede duas execuções E08
simultâneas do mesmo usuário no mesmo host.

O texto da demanda é incluído no corpo público do PR: não coloque nele segredos
nem dados operacionais. Não exponha o Chat à rede; ele não tem autenticação
própria. O fluxo requer árvore Git limpa e base local idêntica à remota.
Ao desenvolver no próprio repositório, use uma cópia limpa separada para rodar
o Chat, sem descartar alterações locais. Para validação antes do merge, o
operador pode configurar `PANDORINHA_EXECUTION_BASE` no processo servidor para
uma branch publicada e sincronizada; o usuário do Chat não escolhe argumentos.

O E08 emite eventos de etapa gerados pelo host, sem repassar ao navegador a
saída livre do modelo. O histórico conversacional continua no OpenCode; o
acompanhamento da execução fica somente na memória do servidor e não sobrevive
ao seu reinício. Ao perder o acompanhamento, verifique o PR e CI no GitHub
antes de iniciar outra demanda. O bloqueio vale enquanto o processo E08 estiver
ativo; não garante controle de contêineres órfãos após interrupção abrupta.

## Evidências e limites

- TDD: `npm test` inicialmente falhou por ausência de `execution.mjs`; após a
  implementação, passou. Um segundo teste falhou porque um processo encerrado
  com erro podia ser apresentado como sucesso; passou após a correção.
- `npm test`: sete testes passaram, incluindo aprovação, argumentos, progresso,
  concorrência no servidor e tratamento de erro. A execução Docker foi simulada
  nesses testes; não são evidência de execução real.
- `python3 -m unittest discover -s tests -v`: verifica o fluxo existente e o
  bloqueio entre processos. `npm run build` compilou a interface e as rotas.
- A cobertura do módulo de execução é parcial; interface visual e isolamento
  contra código hostil não estão comprovados.
- **Validação de uma demanda real pelo Chat pendente.** Não há aceite funcional
  do E13 até observar execução, PR e CI de uma demanda solicitada e aprovada
  pelo usuário. Nenhum merge automático é realizado.

# M04 E13 — Execução integrada pelo Chat

O assistente continua sem acesso a shell ou edição. Após a conversa, o usuário
transcreve a demanda final em **Preparar execução**; o botão **Aprovar e
executar** é a única aprovação. O backend invoca `scripts/run_e08.py` com
argumentos fixos, demanda em arquivo temporário privado, branch gerada e base
`main`. O E08 mantém Docker isolado, credenciais separadas, no máximo duas
correções e publicação sem merge. A reserva de execução do Chat fica em
memória e não sobrevive ao reinício do servidor. Separadamente, o E08 usa
`flock` não bloqueante para impedir execuções simultâneas que usem o mesmo
arquivo de lock e compartilhem a semântica de `flock`.

Antes da aprovação, o usuário deve selecionar explicitamente implementação; o
backend recusa tipo ausente ou validação operacional antes de preparar arquivos
ou iniciar o E08. Validação operacional sem implementação não é suportada por
este fluxo. A escolha é uma declaração do usuário, não uma verificação
semântica: selecionar implementação para uma demanda apenas de validação não
é detectado automaticamente. Ao editar o rascunho, a escolha é apagada.

O texto da demanda é incluído no corpo público do PR: não coloque nele segredos
nem dados operacionais. Não exponha o Chat à rede; ele não tem autenticação
própria. O fluxo requer árvore Git limpa e base local idêntica à remota.
Ao desenvolver no próprio repositório, use uma cópia limpa separada para rodar
o Chat, sem descartar alterações locais. Para validação antes do merge, o
operador pode configurar `PANDORINHA_EXECUTION_BASE` no processo servidor para
uma branch publicada e sincronizada; o usuário do Chat não escolhe argumentos.

O E08 emite eventos de etapa gerados pelo host, sem repassar ao navegador a
saída livre do modelo. O histórico conversacional continua no OpenCode; o
acompanhamento da execução é persistido por conversa. Após reinício, uma
execução anteriormente ativa fica não confirmada e o processo pode ainda estar
ativo. Antes de iniciar outra demanda, verifique o processo E08 anterior, o PR
e o CI no GitHub. O bloqueio não garante controle de contêineres órfãos após
interrupção abrupta.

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
- **Encerramento funcional:** no [PR #41](https://github.com/barbosarafael/pandorinha/pull/41),
  o usuário confirmou a implementação funcional; o PR foi publicado e o CI
  aprovado. Não houve intervenções técnicas humanas, houve uma rodada de
  correção e o tempo total foi de 344 segundos. O consumo de tokens é
  desconhecido e a utilização efetiva do ECC ainda não foi comprovada. Não se
  presume merge; nenhum merge automático é realizado. Essa jornada não prova
  repetibilidade nem elimina os limites anteriores.

### Correção do ambiente de execução

A demanda real de alteração do cabeçalho foi iniciada pelo Chat, mas terminou
sem PR após duas correções: a imagem não tinha Node.js e npm para testar o Chat.
Essa tentativa não foi repetida nesta correção.

- Jornadas derivadas da solicitação: disponibilizar Node 22 e npm no mesmo
  contêiner restrito; executar instalação, testes e build do Chat no CI.
- TDD: `python3 -m unittest discover -s tests -p 'test_e0[57]*.py' -v`
  inicialmente falhou por ausência de Node e do CI do Chat; após a alteração,
  os cinco testes passaram. Eles verificam a configuração, não a execução do CI.
- `docker build -t pandorinha-e05:local docker` reconstruiu a imagem; com usuário
  não root, raiz somente leitura e os limites do E08, `node --version` retornou
  `v22.23.5` e `npm --version` retornou `10.9.9`. A imagem Node de origem e
  a action do CI estão fixadas por digest e commit, respectivamente.
- O fluxo autônomo, suas permissões e o volume de credenciais não foram alterados
  nem revalidados. A verificação de versão não comprova a execução de testes ou
  build do Chat dentro do contêiner. Os testes estáticos não têm uma métrica de
  cobertura funcional aplicável; naquela tentativa a validação real ponta a
  ponta ainda estava pendente, posteriormente exercitada no PR #41 acima.

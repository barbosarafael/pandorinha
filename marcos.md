# Marcos da Pandorinha

**Objetivo:** ser uma fábrica de software cada vez mais autônoma, em que a pessoa só pede com `/build` e aprova.

A pessoa continua aprovando o plano e fazendo o merge. Agentes nunca fazem merge nem push para a main.

## Ordem

Primeiro a fábrica fica confiável construindo a si mesma. Só depois sai para outros produtos.

| Marco | Pronto quando |
|---|---|
| **M1. Entrega confiável** (concluído) | Itens abaixo concluídos |
| **M2. Demandas grandes** (concluído) | Uma ideia vira várias entregas em ordem, com avanço visível |
| **M3. Só pelo painel** (concluído) | Um pedido vai do texto ao merge sem abrir o Claude Code (o merge segue sendo da pessoa) |
| **M4. Gostoso de usar** (concluído) | Itens abaixo concluídos |
| **M5. Medir e gastar menos** | A pessoa vê onde os tokens vão, em todo o consumo do projeto, e o gasto por pedido cai sem aumentar o retrabalho |
| **M6. Primeiro produto de fora** | Um software que a pessoa usa sai do zero e funciona |

Marco atual: M5.

## M1. Entrega confiável (concluído)

- [x] Testes automáticos em toda PR: relógios, estados do painel e bloqueio de merge
- [x] O revisor abre o painel e confere o que a pessoa veria
- [x] Ensaios do que nunca rodou de verdade: agente interrompido, duas reprovações e cancelamento
- [x] Placar dos pedidos seguidos sem retrabalho
- [x] 5 pedidos seguidos com merge e sem precisar voltar para corrigir (5 de 5)

Se um pedido precisar de correção depois do merge, a contagem zera e a falha vira um teste.

## M2. Demandas grandes (concluído)

Duas ideias grandes entregues em ordem:

1. [acompanhar-ideias](entregas/acompanhar-ideias.md) (2 de 2)
2. [conduzir-ideias](entregas/conduzir-ideias.md) (5 de 5)

## M4. Gostoso de usar (concluído)

Nesta ordem:

- [x] Agente de segurança que confere se está tudo certo no que vai ser entregue
- [x] Menos aprovações enquanto o Construtor trabalha
- [x] Tela minimalista
- [x] Aviso no computador quando a fábrica precisar da pessoa
- [x] Fila de pedidos
- [x] Backlog na tela
- [x] Ajustar o plano conversando
- [x] Anexar print no pedido
- [x] Desfazer uma entrega (o merge segue sendo da pessoa)
- [x] Menos regras no Chat: acabar com o "fora do marco"; ideia nova entra direto no Backlog
- [x] Remover a Fila (botão Pôr na fila e a lista): o painel só ataca o Backlog
- [x] Desfazer qualquer entrega em Construídos, não só a mais recente, tenha a PR vindo do painel ou de fora dele

## M5. Medir e gastar menos

Pronto quando a pessoa vê onde os tokens vão, em todo o consumo do projeto, e o gasto por pedido cai sem aumentar o retrabalho.

Nesta ordem:

- [x] Registrar o gasto por agente e por tarefa nos pedidos do painel
- [x] Registrar o restante do consumo do projeto: conversas no terminal, coordenação do /build e os agentes acionados por ele
- [x] Mostrar na tela: total por dia, por origem (painel ou terminal), por pedido, por agente e por tarefa

Regras do marco:
- Gasto fora de uma tarefa aparece como "sem tarefa", para a soma fechar com o total.
- Conta o que o Claude Code registra neste computador para este projeto. Registros de pastas antigas da Pandorinha entram no histórico, identificados à parte.

## Ideias

- [x] No painel, o tempo total do construtor não bate com a soma dos tempos das tarefas.
- [x] No backlog, além do botão começar para cada tarefa, preciso de um botão de "Remover". Com isso, a tarefa irá sumir do backlog
- [ ] Precisamos incluir uma forma de fazer várias tarefas de uma só vez, não ter que escolhar uma a uma. Isso vai servir tanto para começar, quanto para excluir "Remover" tarefas do Backlog
- [ ] O plano não está renderizando o markdown
- [ ] O plano precisa ser um resumo pequeno
- [ ] Caso o plano tenha alguma dúvida ou validação que precisa fazer para o humano, precisa deixar claro, pq hoje é só um monte de texto
- [ ] O plano está carregado de avisos
- [ ] Validar se a contagem da M1 ainda está rolando
- [ ] Tem muito texto solto ali no toggle de "Ver tarefas, tempos e resultados" (print)
- [ ] Após o merge de uma PR o chat tem que ser limpo, com /clear, por exemplo e deve mostrar somente a última PR (junto com link) dizendo que o chat está atualizado

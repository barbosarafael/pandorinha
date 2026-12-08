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
| **M4. Gostoso de usar** | Itens abaixo concluídos |
| **M5. Primeiro produto de fora** | Um software que a pessoa usa sai do zero e funciona |

Marco atual: M4.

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

## M4. Gostoso de usar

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
- [ ] Menos regras no Chat: acabar com o "fora do marco"; ideia nova entra direto no Backlog
- [ ] Remover a Fila (botão Pôr na fila e a lista): o painel só ataca o Backlog
- [ ] Desfazer qualquer entrega em Construídos, não só a mais recente, tenha a PR vindo do painel ou de fora dele

## Depois

Ideias fora do marco atual ficam guardadas aqui.

- O aviso automático ao apertar Esc não foi comprovado.
- No painel, o tempo total do construtor não bate com a soma dos tempos das tarefas.

## Como escolher o próximo pedido

Ele precisa aproximar o marco atual. Melhoria que não aproxima fica para depois.

# Marcos da Pandorinha

**Objetivo:** ser uma fábrica de software cada vez mais autônoma, em que a pessoa só pede com `/build` e aprova.

A pessoa continua aprovando o plano e fazendo o merge. Agentes nunca fazem merge nem push para a main.

## Ordem

Primeiro a fábrica fica confiável construindo a si mesma. Só depois sai para outros produtos.

| Marco | Pronto quando |
|---|---|
| **M1. Entrega confiável** | Itens abaixo concluídos (os 5 pedidos seguidos sem retrabalho ficaram para depois) |
| **M2. Demandas grandes** | Uma ideia vira várias entregas em ordem, com avanço visível |
| **M3. Só pelo painel** | Um pedido vai do texto ao merge sem abrir o Claude Code (o merge segue sendo da pessoa) |
| **M4. Primeiro produto de fora** | Um software que a pessoa usa sai do zero e funciona |

## M1. Entrega confiável

- [x] Testes automáticos em toda PR: relógios, estados do painel e bloqueio de merge
- [x] O revisor abre o painel e confere o que a pessoa veria
- [x] Ensaios do que nunca rodou de verdade: agente interrompido, duas reprovações e cancelamento
- [x] Placar dos pedidos seguidos sem retrabalho
- [ ] 5 pedidos seguidos com merge e sem precisar voltar para corrigir (**adiado** por decisão da pessoa em 07/12/2026)

Se um pedido precisar de correção depois do merge, a contagem zera e a falha vira um teste.

## Depois

Ideias fora do marco atual ficam guardadas aqui.

- O aviso automático ao apertar Esc não foi comprovado.

## Como escolher o próximo pedido

Ele precisa aproximar o marco atual. Melhoria que não aproxima fica para depois.

# Guia rápido da Pandorinha

Você pede, os agentes planejam, constroem e revisam. Você aprova o plano, e **só você faz o merge**.

## 1. Pedir

Em um terminal, ligue o painel e abra http://localhost:8765:

```bash
python3 painel/servidor.py
```

Em outro terminal, na pasta do projeto, abra o Claude Code:

```bash
claude
```

Digite `/build` seguido do que você quer. Exemplo:

```
/build crie um guia.md explicando como pedir, aprovar e fazer o merge
```

Faça um pedido por vez. Se houver mudanças não salvas no projeto, a fábrica avisa e para.

## 2. Aprovar

Leia o plano e responda:

- `ok`: o plano está certo, pode construir.
- `ajustar ...`: diga o que mudar. Você recebe um novo plano para avaliar.
- `cancelar`: o pedido para aqui.

Durante o trabalho, o Claude Code pode pedir permissão para editar arquivos, fazer commit ou enviar a branch. **Leia cada pedido antes de aceitar.**

### Se a revisão não passar

A fábrica tenta corrigir até 2 vezes. Se ainda assim a revisão não passar, ela explica o motivo e para, e o painel mostra "decidir sobre a revisão". Leia os apontamentos e decida o que fazer: converse sobre eles no Claude Code ou deixe o pedido de lado.

## 3. Fazer o merge

Com a revisão aprovada, você recebe o link da PR. Abra e confira:

- **Mudanças:** é o que você pediu e aprovou?
- **Parecer:** o que o revisor concluiu e apontou?
- **Alerta da fábrica:** se aparecer **ATENÇÃO: esta PR altera a própria fábrica**, olhe com cuidado os arquivos listados.

O parecer e o alerta aparecem no Claude Code, junto com o link da PR.

Se estiver tudo certo, faça o merge no GitHub. Os agentes nunca fazem merge.

Depois do merge, saia do Claude Code, atualize o projeto e abra o Claude Code de novo:

```bash
git switch main && git pull
claude
```

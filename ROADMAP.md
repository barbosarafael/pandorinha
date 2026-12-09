# Roadmap da Pandorinha

## Objetivo e para quem

A Pandorinha é uma fábrica de software em que uma única pessoa pede no chat ou no painel. Os agentes planejam, constroem, revisam e checam a segurança. Só essa pessoa aprova o plano e faz o merge.

**Objetivo:** ficar confiável o bastante para criar outros projetos.

## Princípios

- O merge é sempre da pessoa.
- Nada de gastar acima do teto, contratar serviços ou publicar na internet sem aprovação explícita.
- Dados reais ficam fora do alcance dos agentes.
- Mudanças pequenas e verificáveis.

## Placar de confiança

São 7 luzes. Cada uma diz se a fábrica já merece confiança naquele ponto.

| Luz | O que significa |
|---|---|
| Nada entra sem eu ver | Toda mudança passa por PR, com varredura de segredos e dependências, e só entra com o merge da pessoa |
| Não faz mal ao que é meu | Os agentes trabalham em ambiente isolado, longe dos dados reais |
| Acerta de primeira | 9 em 10 pedidos de exemplo saem certos sem correção |
| Pega os próprios erros | 9 em 10 defeitos plantados de propósito são encontrados pela revisão e pela checagem de segurança |
| Me deixa decidir rápido | A tela do merge mostra as provas, e a pessoa decide sem caçar informação |
| Não me surpreende no custo | O gasto fica dentro do teto mensal e de cada pedido, com aviso antes de chegar lá |
| Aguenta o uso real | 5 entregas seguidas sem precisar de correção |

**Regra:** todas as luzes verdes por 14 dias seguidos. Se alguma apagar, a contagem recomeça. A pessoa pode liberar antes.

## Como a expansão acontece

Depois do placar verde, um projeto de cada vez. Cada projeto novo começa com 3 perguntas:

1. Tem dados sensíveis?
2. Precisa de internet?
3. Qual é o orçamento mensal?

## Fora de escopo

- Contratar serviços, publicar na internet e gastar acima do teto sem aprovação.
- Agentes fazendo merge.

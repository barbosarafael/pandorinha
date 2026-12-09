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
| **M5. FinOps da Pandorinha** | A pessoa vê onde os tokens vão, em todo o consumo do projeto, e o gasto por pedido cai sem aumentar o retrabalho |
| **M6. Placar de confiança** | As 7 luzes do [ROADMAP](ROADMAP.md) ficam verdes por 14 dias seguidos |
| **M7. Expandir projeto a projeto** | Um software que a pessoa usa sai do zero e funciona |

Marco atual: M5.

## M1. Entrega confiável (concluído)

- [x] Testes automáticos em toda PR: relógios, estados do painel e bloqueio de merge
- [x] O revisor abre o painel e confere o que a pessoa veria
- [x] Ensaios do que nunca rodou de verdade: agente interrompido, duas reprovações e cancelamento
- [x] Placar dos pedidos seguidos sem retrabalho
- [x] 5 pedidos seguidos com merge e sem precisar voltar para corrigir (5 de 5)

A contagem foi encerrada com o marco concluído. Correção depois do merge continua virando teste.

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

## M5. FinOps da Pandorinha

Pronto quando a pessoa vê onde os tokens vão, em todo o consumo do projeto, e o gasto por pedido cai sem aumentar o retrabalho.

Nesta ordem:

- [x] Registrar o gasto por agente e por tarefa nos pedidos do painel
- [x] Registrar o restante do consumo do projeto: conversas no terminal, coordenação do /build e os agentes acionados por ele
- [x] Mostrar na tela: total por dia, por origem (painel ou terminal), por pedido, por agente e por tarefa
- [x] Régua confiável: painel e terminal na mesma unidade, conferidos com o /usage
- [x] Linha de base do custo por entrega
- [x] Raio-X dos 3 maiores desperdícios na aba Consumo
- [x] Cortes, um por vez, com antes e depois
- [x] Aviso quando um pedido passar do orçamento

Regras do marco:
- Nenhuma economia vale se piorar a entrega.
- Cortes de custo só depois das luzes "Acerta de primeira" e "Pega os próprios erros" ficarem verdes.
- Gasto fora de uma tarefa aparece como "sem tarefa", para a soma fechar com o total.
- Conta o que o Claude Code registra neste computador para este projeto. Registros de pastas antigas da Pandorinha entram no histórico, identificados à parte.

## M6. Placar de confiança

Pronto quando as 7 luzes do [ROADMAP](ROADMAP.md) ficam verdes por 14 dias seguidos.

- [ ] Placar na tela do painel
  - Pronto quando: o painel mostra as 7 luzes, cada uma verde ou apagada, com o motivo.
- [ ] Luz "Nada entra sem eu ver"
  - Pronto quando: a proteção da main está confirmada e cada PR passa por varredura de segredos e dependências.
- [ ] Luz "Não faz mal ao que é meu"
  - Pronto quando: os agentes rodam em ambiente isolado, sem acesso a dados reais.
- [ ] Luz de custo
  - Pronto quando: o teto mensal fica só em arquivo local fora do Git, há aviso ao chegar perto e limite por pedido.
- [ ] Pedidos de exemplo
  - Pronto quando: há cerca de 20 pedidos de exemplo, incluindo casos com instruções escondidas, e os rastros opcionais ficam guardados só localmente.
- [ ] Luz "Acerta de primeira"
  - Pronto quando: 9 em 10 pedidos de exemplo saem certos.
- [ ] Luz "Pega os próprios erros"
  - Pronto quando: 9 em 10 defeitos plantados são encontrados.
- [ ] Luz "Me deixa decidir rápido"
  - Pronto quando: a tela do merge mostra as provas e o visual do painel tem testes.
- [ ] Luz "Aguenta o uso real"
  - Pronto quando: 5 entregas seguidas saem sem correção.
- [ ] Avaliação automática a cada mudança nos agentes
  - Pronto quando: toda mudança nos agentes roda os pedidos de exemplo e mostra o resultado na PR.
- [ ] Engrenagem mais simples
  - Pronto quando: os agentes respondem em formato fixo, o painel lê o progresso, há um fluxo único, a versão do Claude Code é checada e o bloqueio de merge ficou mais simples.

## Ideias

- [x] No painel, o tempo total do construtor não bate com a soma dos tempos das tarefas.
- [x] No backlog, além do botão começar para cada tarefa, preciso de um botão de "Remover". Com isso, a tarefa irá sumir do backlog
- [x] O plano não está renderizando o markdown
- [x] O plano precisa ser um resumo pequeno
- [x] Caso o plano tenha alguma dúvida ou validação que precisa fazer para o humano, precisa deixar claro, pq hoje é só um monte de texto
- [x] Validar se a contagem da M1 ainda está rolando

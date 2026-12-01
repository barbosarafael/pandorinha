# M03 E08 — Fluxo reutilizável

## Uso

Requer a imagem e o volume autenticado de [E05](m02-e05-ambiente.md), Docker,
Git e `gh` autenticado no host. A conta GitHub precisa poder publicar branches e
abrir PRs. A base local deve coincidir com a branch remota e a árvore deve estar
limpa. Escreva a demanda em arquivo UTF-8 fora do repositório, sem segredos:

```sh
python3 scripts/run_e08.py --base main --branch feat/exemplo \
  --title "Uma demanda útil" --demand /caminho/demanda.txt
```

O fluxo clona a base local, cria branch em uma cópia Git não montada, entrega
uma cópia sem `.git` ao OpenCode no Docker e copia os arquivos resultantes de
volta; links simbólicos, arquivos especiais e `.git` são recusados. Cria commit,
usa o publicador do host, abre PR e aguarda os checks via `gh`. Não executa
código da demanda no host e não faz merge. A demanda integra o corpo público
do PR. A branch remota não pode existir. `--base` permite testar uma mudança do
próprio fluxo numa branch de PR, sem pressupor que já tenha sido mergeada.

## Limites

Uma falha interrompe a execução; não há correção automática ou tentativa
adicional (E09). Se push funcionar e criação de PR falhar, a branch remota
permanece para inspeção humana. Se checks não estiverem disponíveis ou falharem,
o PR pode continuar aberto sem CI aprovado. Revise o PR e seus checks antes de
qualquer merge humano. Não há proteção de `main` comprovada no GitHub.

O volume de autenticação OpenCode fica acessível ao código dentro do contêiner;
rede, workspace e Docker não são sandbox contra código hostil. Não forneça
demandas ou código não confiáveis. A separação evita montar credenciais GitHub
ou HOME do host, mas não garante que o modelo não exponha dados do volume.
O fluxo não analisa semanticamente o diff ou segredos gerados: CI verde não
substitui revisão humana. O modelo e a imagem seguem os nomes usados no E05.
O workspace sem Git impede checkpoints TDD no contêiner; o commit de entrega é
feito no host após a execução.

## Testes do fluxo

As jornadas e testes foram derivados da solicitação E08. RED:
`python3 -m unittest discover -s tests -p test_e08_flow.py -v` falhou porque
`scripts/run_e08.py` não existia. GREEN: o mesmo comando passou com 3 testes,
cobrindo validação de nomes, sincronização de adições/alterações/exclusões e
recusa de links e metadados Git. Eles não simulam Docker, GitHub ou o provedor;
a execução real é evidência separada. Não há ferramenta de cobertura configurada.

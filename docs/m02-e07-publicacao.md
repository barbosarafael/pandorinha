# M02 E07 — Publicação com separação de credenciais

O PR #6 foi confirmado como mergeado antes desta execução. A demanda única foi
criar CI para os testes Python existentes. O OpenCode no Docker usou a skill ECC
`tdd-workflow`, sem novos agentes. No contêiner, o teste de configuração falhou
pela ausência do workflow e passou depois de sua criação; a suíte completa
executou 9 testes com `python -m unittest discover -s tests`, com sucesso.
Não houve checkpoints TDD nem medição de cobertura. O teste verifica texto,
não interpreta o YAML nem substitui o CI remoto.

O workflow executa em push e PR, com `contents: read`; checkout foi fixado ao
commit da tag oficial `actions/checkout` v4.2.2, confirmado pela API GitHub.
O resultado remoto deve ser consultado nos checks do PR.

## Publicação

`scripts/publish_e07.sh` é específico desta execução: exige a branch
`feat/m02-e07-publicacao`, árvore limpa e faz push apenas para essa branch e
abre PR para `main`. Não aceita nome de branch arbitrário, não faz merge e
desabilita hooks Git no push. É executado no host após o commit; não executa
testes ou código produzido no contêiner. O PR contém somente arquivos selecionados
e inspecionados antes do commit. Seu próprio código precisa ser confiável e
revisado antes de qualquer reutilização; não é um publicador genérico.

A cópia montada no contêiner foi um clone independente sem remoto Git, sem
credenciais GitHub, sem HOME do host e sem socket Docker. O volume de autenticação
OpenCode permaneceu disponível ao contêiner conforme E05; código nele executado
pode acessar esse volume. Rede, Docker e o workspace gravável não constituem
isolamento absoluto contra código hostil.

## Limites

No plano gratuito com repositório privado, a API de proteção de branch retornou
403. Não existe proteção de `main` demonstrada: o script limita **este fluxo**,
mas credenciais com escrita ou administradores ainda podem fazer push ou merge
fora dele. A exclusividade humana do merge é uma regra operacional, não garantia
imposta pelo GitHub. O token do host não foi entregue ao contêiner; o script
usa a autenticação Git/GitHub já configurada no host. CI verde não equivale à
revisão nem ao merge humano.

# M02 E06 — Desenvolvimento autônomo

## Plano e escopo

Demanda: verificar referências literais a arquivos na configuração do projeto,
sem rede nem credenciais. O `planner` local propôs percorrer valores JSON,
resolver caminhos relativamente ao arquivo de configuração, distinguir erro de
referência ausente de erro de leitura, testar a CLI e revisar independentemente.
O `tdd-guide` local recomendou `unittest`, fixtures temporárias, execução da
CLI e testes para aninhamento, múltiplas referências, diretórios e erros.
A implementação, contrato e limites estão no [README](../README.md).
Não foi proposto arquivo de plano separado. A localização lógica da referência
no JSON, sugerida pelo planner, não foi implementada; o diagnóstico identifica
o caminho faltante.

## Evidências TDD

Skill local `tdd-workflow` carregada; testes em
`tests/test_e06_file_references.py`, via subprocesso e arquivos temporários.

| Garantia | Evidência |
| --- | --- |
| Valores aninhados, múltiplas referências e resolução relativa ao JSON | Teste da CLI executada com diretório corrente `/`. |
| Ausência ou diretório no lugar de arquivo | Saída 1 e `stderr` identifica ambos os caminhos. |
| JSON inválido ou configuração ausente | Saída 2. |
| Nenhuma referência reconhecida | Saída 0, inclusive valores não string. |
| Aninhamento excessivo e NUL no caminho | Sem traceback; NUL é reportado como referência inválida. |

- RED inicial: `python3 -m unittest discover -s tests -p 'test_e06_file_references.py' -v`
  executou 4 testes, `FAILED (failures=3)`: o executável Python não encontrou
  `scripts/check_file_references.py`. O teste que esperava código 2 passou
  incidentalmente porque o próprio Python retornou 2; não era prova do tratamento.
- GREEN inicial: o mesmo comando executou 4 testes, `OK`, após implementar a CLI.
- Revisão: o `code-reviewer` independente apontou `RecursionError` em JSON
  profundo e possível `ValueError` por NUL em algumas versões Python. Não
  executou testes nem editou arquivos. Para reproduzir, foram acrescentados
  dois testes: o mesmo comando executou 6 testes, `FAILED (failures=1)`,
  com traceback de recursão no percurso; o teste NUL já passou nesta versão
  de Python, logo o segundo risco não foi reproduzido aqui.
- Uma rodada de correção: percurso iterativo, tratamento de recursão na leitura,
  guarda explícita para NUL e escape do diagnóstico. O teste de profundidade
  foi ajustado para aceitar sucesso ou `CONFIG_ERROR`, pois diferentes
  decodificadores Python podem aceitar ou rejeitar a entrada profunda.
  O mesmo comando então executou 6 testes, `OK`.
- Não houve checkpoint Git: a solicitação explicitamente proibiu commits.

## Verificação proporcional e limites

A skill `verification-loop` foi carregada e aplicada proporcionalmente ao
escopo, com Python 3.14.10. `python3 -m py_compile scripts/check_file_references.py
tests/test_e06_file_references.py` concluiu sem saída e com código 0;
`python3 scripts/check_file_references.py` retornou 0 e
`OK: referências literais verificadas` na configuração deste checkout.
`git diff --check` retornou 0; ele não verifica arquivos não rastreados.
Foram inspecionados o diff de `README.md` e `ROADMAP.md`, o estado Git e os
arquivos novos de código, testes e evidências. Nenhum recurso ECC foi editado.
Não há build, type checker ou linter configurado para esta mudança; não foram
instaladas ferramentas. Não foi medida cobertura de linhas ou branches, nem
executado scanner de segredos: a verificação não prova ausência de segredos.
Não houve testes de navegador, CI ou validações anteriores M01/E05.

A revisão ocorreu antes da rodada de correção; não houve segunda revisão
independente. Entre o primeiro e o último evento JSON do OpenCode decorreram
aproximadamente 140 segundos; esse intervalo não inclui preparação do ambiente
nem publicação do PR, portanto não comprova a meta de cinco minutos para o
ciclo completo. A checagem estática não demonstra a aceitação ou
rejeição de configuração inválida pelo OpenCode nem valida permissões,
isolamento, reversão ou segurança para código hostil.

O histórico local mostra E05 mergeado no PR #5 (`a01cda8`). Esta execução foi
feita na cópia `/workspace` disponibilizada; não foi feita nova comprovação
das propriedades do contêiner E05. Não houve intervenção humana intermediária
durante a tarefa. A publicação do PR foi feita no host, para revisão humana;
o merge de E06 permanece pendente e E07 não foi iniciado.

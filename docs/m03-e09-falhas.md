# M03 E09 — Tratamento de falhas

O fluxo E08 solicita implementação, revisão e testes ao OpenCode e recebe seu
relato estruturado. Falhas relatadas, execução sem relatório válido e falhas de
CI podem originar até duas rodadas de correção no total, incluindo revalidação
solicitada ao OpenCode. CI é consultado novamente após publicar uma correção no
mesmo PR. Falhas de preparação ou publicação encerram a execução; não se tenta
criar outro PR. A criação inicial da branch remota também usa lease para
recusar uma branch criada concorrentemente.

O arquivo obrigatório `--result`, fora do repositório, contém status final,
etapa, motivo, histórico de falhas e número de rodadas. Não inclua segredos na
demanda ou nos motivos: esse arquivo e o corpo do PR podem conter informações
fornecidas pelo modelo. Erros de argumentos anteriores ao início do fluxo são
exibidos na linha de comando e não geram o arquivo. Uma interrupção abrupta ou
falha de escrita pode impedir seu registro. Uma branch enviada sem PR ou um PR
com CI reprovado permanece para inspeção humana, sem merge automático.

## Evidência do cenário único

Jornada: após falha persistente de testes, tentar no máximo duas correções e
encerrar informando o motivo. `python3 -m unittest discover -s tests -p
test_e09_failure.py -v`: RED por ausência de `correct_until_ready`; GREEN:
1 teste passou, simulando a falha em três chamadas (inicial e duas correções).
Não houve Docker, provedor, GitHub ou CI reais nesse cenário; publicação,
persistência do arquivo e correção efetiva pelo modelo não foram comprovadas.
Não foram repetidas validações anteriores nem executadas demandas do E10.
Cobertura não medida; o módulo de cobertura não estava disponível no E08 e
não foi instalada infraestrutura adicional.

O modelo pode declarar sucesso incorretamente; o fluxo não verifica
independentemente o conteúdo da revisão ou os testes executados no contêiner.
O cenário não comprova reparo de CI, corridas no GitHub ou autonomia geral.

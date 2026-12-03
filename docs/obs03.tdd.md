# Evidências TDD — OBS03

Jornadas derivadas do escopo aprovado pelo host: acompanhar progresso sem
inferências, preservar dados limitados e recuperá-los, e exportar o histórico.
Os checkpoints abaixo estão na branch de implementação.

| Garantia | RED | GREEN |
| --- | --- | --- |
| Progresso entra após 10.000 observações | `6ee8866`: CI ausente | `92b6600` |
| Histórico truncado não comprova etapa; título e agente aparecem | `5ee1cbd` | `8201234` |
| Chamadas shell agrupadas e tempo desde observação | `6ed5f5a` | `f32b3a6` |
| Resultado validado e falhas retidas | `0610f14` | `3fc54b7` |
| Timestamp nulo não reutiliza horário anterior | `ef681f5` | `5d89b99` |
| Deduplicação FIFO limitada a 10.000 | `26a9222` (export ausente) | `678b3d1` |
| Resumo inconsistente não comprova estado | `181844d` | `6c31601` |
| Resumo sem progresso não promove evento anterior | `121d13b` | `dacc24c` |
| Histórico legado não comprova último horário recebido | `4101611` | `8b19f0a` |
| Saída não zero, etapas não observadas e recolhimento conjunto | `0286d44`: três falhas esperadas | `83421d6`: 16 testes passaram |
| Rótulos neutros e progresso recuperado do resumo | `9ba1b45`: três falhas esperadas | `4eede4c`: 25 testes passaram |

Nos ciclos anteriores, o comando executado foi
`cd chat && node --test test/obs03.test.mjs`, com falha esperada antes e
aprovação depois. Os testes adicionais em `chat/test/obs03.test.mjs` cobrem
persistência e recuperação, deduplicata com timestamp nulo, retenção de
progresso quando só existem eventos oficiais e carga superior a 10.000.
Após a revisão independente, a proteção original contra sucesso com saída não
zero foi restaurada; o RED/GREEN correspondente está registrado acima.

Execuções anteriores às correções de revisão: `npm test` no Chat passou 89 testes;
`python3 -m unittest discover -s tests` passou 103 testes; `npm run build`
no Chat passou. Os testes de interface são de
renderização estática: não houve teste em navegador real ou leitor de tela.
Não foi medida cobertura percentual. A revisão independente final e CI remoto
cabem ao host e não são comprovados por estas evidências. Os gates completos
precisam ser executados novamente após as correções de revisão.

Após as correções: `python3 -m unittest discover -s tests` passou 103
testes; `cd chat && npm test` passou 94 testes, após atualizar os testes
do contador removido para verificar as rodadas na linha do tempo;
`cd chat && npm run build` passou. A validação visual em navegador permanece
pendente e será realizada pelo usuário.

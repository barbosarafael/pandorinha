# E1-T1 — Integridade da instalação no CI

## Escopo e diagnóstico (04/12/2026)

Restaurar instalação, testes e build sem enfraquecer a integridade. Não alterar
versões, gates, roadmap ou comportamento do chat.

A main `39e9444a84b018226406763495b349c3e37042b9` falhou na
[execução 47333034764](https://github.com/barbosarafael/pandorinha/actions/runs/47333034764),
job `145041276623`: Python passou, `npm ci` falhou com `EINTEGRITY` e testes
do chat/build foram ignorados pelo workflow após a falha.

O histórico (`git show 2159c89 -- chat/package-lock.json`) comprova que o upgrade
mudou versões, URLs e dependências dos três pacotes de 2.4.3 para 2.4.4,
mas manteve seus três campos `integrity` anteriores.

Para cada pacote, foram consultados os metadados HTTPS de
`https://registry.npmjs.org/@opencode%2f<PACOTE>/<VERSÃO>` e baixados os
tarballs indicados em `dist.tarball`, para ambas as versões. O SHA-512 dos
bytes foi calculado com `hashlib.sha512` e codificado em base64:

| Pacote | Hash do lock antes da correção = metadata e bytes 2.4.3 | Metadata e bytes 2.4.4 |
| --- | --- | --- |
| `@opencode/client` | `sha512-R3hec2CO9EyRbOZM4xvbCetp2lmbCb7+I3AgmjSqOeKBF7xj7pRL3lTamEHwiyMGdk2vFzzily3SgsOVk8sghg==` | `sha512-e52ZchFrPBfdCWhAK8IvdxTxksRTrQJbvnH/JYMBxGQXHeWF39W71/BARPsIUJBhh0hANrMzUoHfFY4MLAqlgA==` |
| `@opencode/protocol` | `sha512-SBWqrDzC2su/ZdkpbAMokME9vy58RcEVqe98bra0F8q+OaGGmzBGpFMvldFmW+76fiV2n7vsRYQA4gqlb+JeQg==` | `sha512-ZGICmCCL3Ad8tBWOLa5flpd/u09Qvo96JUee8NDt1UR4XzHRD+jCZus37wWNDkZgISpF3QZvbKChNQgSxKjLxQ==` |
| `@opencode/schema` | `sha512-+LJ+ARX5cmbqNfATqtyj14Bzhh/+o7qfwv/t0/23QBj8L3mj4Mg3HPq/JFUdWfzMkBZdH7nRepl8BbXUtYtUlg==` | `sha512-2+Y6jR58lu4hHA9kXZqRrBlJmnTUPGqagQ1T5PBfIHreDAUrkuKv/aPQ3Lgx9Bpdp2YZJUO4N50KbFZL9Zo+bQ==` |

Os tarballs 2.4.4 contêm `package/package.json` com nomes, versões e
dependências correspondentes às entradas do lock. O registry efetivo local
(`npm config get registry`) é `https://registry.npmjs.org/`; o workflow não
configura registry alternativo e não há `.npmrc` rastreado no projeto.

Uma cópia dos manifests anteriores à correção, instalada com `npm ci` e cache
isolado novo, reproduziu `EINTEGRITY`: `schema` recebeu o hash 2.4.4 acima,
com 194444 bytes, exatamente como no CI. Isso demonstra a inconsistência do
lock independentemente de cache previamente existente.

**Causa identificada:** hashes da versão 2.4.3 preservados no upgrade para
2.4.4. Não há evidência de que os tarballs recebidos divirjam dos metadados
publicados. Essa comparação não constitui auditoria de segurança do conteúdo
publicado nem prova independente sobre a cadeia de fornecimento.

## Correção e validação

Somente os três campos `integrity` são corrigidos para os hashes 2.4.4
verificados. URLs, versões e todas as demais entradas permanecem intactas.
Nenhum gate, script ou verificação de integridade foi desativado.

Ambiente local: Node `v22.23.3`, npm `10.9.9`; usar `python3` porque o
executável `python` não está disponível neste host. A reprodução falhando é
o teste de regressão anterior à correção; não se adicionam testes artificiais
que apenas dupliquem os hashes.

Validações posteriores executadas sequencialmente, todas com exit code zero:

1. `python3 -m unittest discover -s tests`: 103 testes aprovados.
2. Em `chat`, `npm ci --cache <diretório novo isolado>`: instalação aprovada,
   167 pacotes adicionados e auditoria npm reportando zero vulnerabilidades.
3. Em `chat`, `npm test`: 100 testes aprovados, nenhum ignorado.
4. Em `chat`, `npm run build`: compilação, TypeScript e geração de páginas
   aprovados.

`git diff --check` passou. Comparação estrutural dos JSONs antes/depois
confirmou que somente as três integridades mudaram. Inspeção limitada de
padrões de segredos nos dois arquivos da alteração não encontrou ocorrências;
isso não comprova ausência geral de segredos. Não há script de lint nem
limiar de cobertura definido no manifest; não foram adicionados gates.

Planner, architect e revisão independente antecipada foram executados
sequencialmente; arquitetura e revisão antecipada emitiram **APROVADO**.
A revisão final e o aceite remoto ainda dependem das etapas seguintes.
O aceite remoto exige CI aprovado no PR; não há autorização para merge.

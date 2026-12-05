# Procedência do subconjunto ECC

Origem: <https://github.com/affaan-m/ECC>, versão declarada `2.2.3`,
commit `4adeee6732a12d1540f49a4d50a38ce8c97f9a53`. O commit é posterior à
tag `v2.2.3`. A licença MIT e o copyright originais estão em `ECC-LICENSE`.
Os hashes abaixo são SHA-256 dos bytes da origem e do destino, respectivamente.

| Origem no ECC | Destino no Pandorinha | SHA-256 origem | SHA-256 destino |
| --- | --- | --- | --- |
| `LICENSE` | `.opencode/ECC-LICENSE` | `326146379f01bb137c0a5d3c54770c1aa31076705c8b88a7f6b26a460f6221b2` | `326146379f01bb137c0a5d3c54770c1aa31076705c8b88a7f6b26a460f6221b2` |
| `.opencode/prompts/agents/planner.txt` | mesmo caminho | `0d9ae49bce774361af008a9eaa92300a25bc62318f38edc8a71e59dd76a328a5` | `0d9ae49bce774361af008a9eaa92300a25bc62318f38edc8a71e59dd76a328a5` |
| `.opencode/prompts/agents/architect.txt` | mesmo caminho | `fb610c1345de5ec6d3211300b366f6e248643c4cea7b59449b65d7c88c4a7e78` | `fb610c1345de5ec6d3211300b366f6e248643c4cea7b59449b65d7c88c4a7e78` |
| `.opencode/prompts/agents/tdd-guide.txt` | mesmo caminho | `4631ecd4a1c7309b1d11d9219679705a0ac7f9d15344254a50c4b0ebca3b3636` | `d07b60cf52a6497a11208cc28ef40a14e2eee8272c3fd30e68f3e3ad9472763e` |
| `.opencode/prompts/agents/code-reviewer.txt` | mesmo caminho | `0fa7bdae73ac1ac0b8804bfed94c9af414b5e3f8ff3b0e15355298684d244b9d` | `73d014be5b5b69a409f5ee8914d8bf256220bf45acea0259d6e75f3d857a549b` |
| `.opencode/commands/plan.md` | mesmo caminho | `27d67051945ddad0f62e8e54b029195f33308e739f29088f8a34af51adf5beb3` | `ab2f78f90452822c435e78cbcf5016bf800c23a62d2c7828aa1074308c4aa148` |
| `.opencode/commands/tdd.md` | mesmo caminho | `0f57c5163f089e0350b2cf45d0578780bfa5902a878384b568b6d77bc2a23cdb` | `5e04a6368832277c620422f9ea6d3edd2a6a46c47c6534e3a6de04c0dfa9543a` |
| `.opencode/commands/code-review.md` | mesmo caminho | `0a4687d21a13b848621ca4aeda4c6fd54f7308d12adbf7ceea432a4b7471807f` | `f337dde53d052d572130219665a33cc3d8c8e066fa6d3424a4457b3e7151188f` |
| `skills/tdd-workflow/SKILL.md` | `.opencode/skills/tdd-workflow/SKILL.md` | `32cadd702f7430e87a626c1e9f4044b11b288ed41588c625f0c3e2a73fea15ce` | `8f3a9486da7aaa0a448c4806728e65e5d4f52af4a5d97ead90a40c84f4196818` |
| `skills/verification-loop/SKILL.md` | `.opencode/skills/verification-loop/SKILL.md` | `9ee288d426660b0c785f534a003a4960fb4d8083a21302d8a4fd9b035b2edbb1` | `4cae84e7e9da1985a96fbb0ba9aca17d8dac9d919e2806ce4aeb6a37e68315c4` |

## Adaptações

- TDD e verificação são contextuais; metas genéricas de cobertura são exemplos,
  não requisitos novos. Gates obrigatórios e critérios aprovados permanecem.
- `opencode.json` configura os quatro agentes ECC existentes com campos V2 e
  prompts locais. Planejamento e revisão têm edição negada; shell requer
  aprovação. O `tdd-guide` pede aprovação para edição e shell. Shell e acesso
  a diretórios externos requerem aprovação também no agente primário.
- `/plan` e `/code-review`: `subtask` substituído por `subagent`. `/tdd`
  executa no primário `build`, com `tdd-guide` como apoio; o scaffold
  obrigatório de TypeScript foi generalizado; a skill local e RED válido são
  exigidos antes da implementação.
- O prompt `tdd-guide` esclarece que TypeScript e npm são exemplos. O
  `code-reviewer` não solicita modificações durante a revisão. A revisão
  inclui arquivos não rastreados relevantes e explicita quatro vereditos,
  distinguindo ressalvas não bloqueantes de violações obrigatórias. Suporta
  revisão antecipada sem diff e revisão final sem Git com limites explícitos;
  recomendações opcionais não se tornam obrigações por causa das ressalvas.
  O pedido de aprovação antes do shell foi substituído pelas permissões
  configuradas (E2-T2): em execução não interativa, a pergunta era cancelada e o
  parecer do plano não era gravado; localmente o OpenCode continua pedindo.
- `tdd-workflow` identifica o runner pelos arquivos do projeto, em vez de
  exigir o detector e dependências de uma instalação ECC externa.
  `verification-loop` explicita que os comandos são exemplos e que `/verify`
  não está incluído, evita exibir valores de segredos e inclui arquivos não
  rastreados. A referência opcional a `bun-runtime` e o exemplo de CI são
  qualificados como não incorporados ou não prontos para produção.

As skills são descobertas pelo diretório nativo `.opencode/skills`, sem
caminho externo configurado. Os comandos não contêm blocos de execução shell
`!` com crases. Não há plugin ECC, hooks ou MCP adicionados. Os exemplos nas
skills e prompts não estabelecem uma stack ou dependências para o Pandorinha.
As permissões locais não são uma sandbox: configurações globais, ancestrais e
políticas podem influenciar a execução. Descoberta efetiva, funcionamento,
isolamento e reversão permanecem para E03.

# M02 E05 — Ambiente de execução e permissões

## Resultado

E05 está **bloqueado**, não concluído. O OpenCode controla ferramentas, mas
comandos e testes executam código com a autoridade do processo; permissões de
ferramentas não são uma sandbox. Não foi feita flexibilização de `opencode.json`
nem de configurações globais. E06 e E07 não foram iniciados.

Uma opção mínima a investigar é `bubblewrap` com namespaces, somente o
workspace descartável montado para escrita, sistema necessário em leitura,
ambiente limpo, sem socket Docker, sem diretório pessoal, sem credenciais e
sem rede. Um worktree, por si só, não é isolamento de segurança. O teste abaixo
não comprova segurança contra todas as formas de escape, nem torna essa opção
um ambiente pronto para desenvolvimento autônomo: sem rede e credenciais ela
não acessa provedor, Git remoto ou GitHub.

## Evidências desta execução

- `git fetch origin`, `git merge --ff-only origin/main`: main sincronizada em
  `907381c`; branch `feat/m02-e05-ambiente` criada a partir dela.
- `docker info --format '{{.ServerVersion}}'`: daemon 28.2.2 disponível;
  `docker image ls` não listou imagens. Não foi montado o socket Docker no
  ambiente de teste.
- O teste abaixo confirmou escrita na área montada, ausência de uma sentinela
  externa, somente interface de loopback e preservação da sentinela no host.
  Ele usa apenas conteúdo temporário criado pelo próprio teste:

```sh
python3 -c 'import os,subprocess,tempfile,pathlib; t=tempfile.TemporaryDirectory(dir="/tmp/opencode"); root=pathlib.Path(t.name); (root/"workspace").mkdir(); (root/"segredo").write_text("sentinela"); code="import os,socket,pathlib; assert not os.path.exists(\"/host-secret\"); assert not os.path.exists(\""+str(root/"segredo")+"\"); assert [n for _,n in socket.if_nameindex()] == [\"lo\"]; pathlib.Path(\"/workspace/prova\").write_text(\"ok\"); print(\"sandbox: escrita local permitida; sentinela inacessível; somente loopback\")"; subprocess.run(["bwrap","--die-with-parent","--unshare-all","--ro-bind","/usr","/usr","--ro-bind","/lib","/lib","--ro-bind-try","/lib64","/lib64","--proc","/proc","--dev","/dev","--tmpfs","/tmp","--bind",str(root/"workspace"),"/workspace","--chdir","/workspace","--clearenv","--setenv","PATH","/usr/bin:/bin","/usr/bin/python3","-c",code],check=True); assert (root/"workspace/prova").read_text()=="ok"; assert (root/"segredo").read_text()=="sentinela"; print("host: sentinela preservada")'
```

Resultado: as duas mensagens esperadas foram impressas, código de saída zero.
O caminho `/tmp/opencode` deve existir; o teste pressupõe Linux, `bwrap`,
Python 3 e os caminhos de bibliotecas indicados.

- `gh api repos/barbosarafael/pandorinha/branches/main/protection` retornou
  HTTP 403: o GitHub solicitou upgrade para Pro ou repositório público para
  habilitar esse recurso. Isso não prova quais outras regras possam existir.
  A proteção de branch necessária não pôde ser confirmada nem configurada.

## Bloqueios para aceite

1. É necessário garantir no servidor que a identidade autônoma possa criar
   branches e PRs, mas não fazer push na `main` nem merge. Permissões de shell
   ou instruções ao modelo não substituem essa garantia: código de testes ou
   outro cliente pode usar uma credencial disponível diretamente. A publicação
   deste PR usa a credencial humana existente, não comprova autonomia segura.
2. Definir e validar como o OpenCode e o provedor operam dentro da fronteira
   isolada sem expor credenciais ou dar acesso irrestrito à rede, e como
   publicar o PR sem entregar ao código em teste autoridade de merge.
3. Só então configurar permissões nativas rotineiras no ambiente isolado,
   considerando precedência global, agentes e políticas; demonstrar operações
   permitidas e negadas, execução de testes e Git, e reversão sem afetar
   configurações ou dados alheios. O teste pontual acima não valida essas
   permissões efetivas nem uma reversão completa.

Para prosseguir, um administrador deve disponibilizar uma proteção de branch ou
regras equivalentes aplicáveis à identidade de automação e uma credencial
restrita verificável, sem capacidade de merge ou escrita direta na `main`.
É também necessária uma decisão sobre acesso seguro ao provedor e publicação
entre a sandbox e o GitHub. Não contornar o bloqueio com uma regra local
permissiva ou expondo a credencial humana ao processo de testes.

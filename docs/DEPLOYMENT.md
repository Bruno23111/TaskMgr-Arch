# Publicação da demonstração do TaskMgr-Arch

A mesma SPA acessa as duas APIs por HTTPS. JWTs, credenciais de banco e dados mutáveis são independentes. O ambiente atende à demonstração acadêmica. Use somente dados fictícios e mantenha os experimentos controlados no ambiente científico existente.

```mermaid
flowchart LR
    GH["GitHub · main protegida pelo CI existente"]
    GH --> V["Vercel Hobby · React/Vite"]
    GH --> M["Render Free · API MVC"]
    GH --> C["Render Free · API Clean Architecture"]
    U["Navegador da banca"] -->|HTTPS| V
    U -->|HTTPS e CORS| M
    U -->|HTTPS e CORS| C
    M -->|TLS e pool| PM[("Neon Free · taskmgr_mvc")]
    C -->|TLS e pool| PC[("Neon Free · taskmgr_clean")]
```

## 1. Preparar o GitHub

Após autorização para publicar, suba a branch e abra um PR para `main`. Em **Settings → Branches**, proteja `main`, exija PR, bloqueie force push e bypass (inclusive administrativo) e exija o check **Build, testes e métricas** de GitHub Actions com branch atualizada. Se o check ainda não aparecer, execute o workflow científico no PR antes de selecionar o nome. Confira também o check do commit final em `main` antes do provisionamento inicial ou de um deploy manual. A proteção no GitHub Free está disponível em repositórios públicos. Se o repositório for privado e a proteção indisponível, mantenha publicação automática desabilitada e use promoção manual após validar o SHA e o CI. A visibilidade do repositório exige decisão do proprietário. [Branches protegidas](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

## 2. Criar os bancos no Neon

1. Crie dois projetos **Free** independentes na mesma região próxima ao Render (Oregon se disponível em ambas as plataformas). Se a região mudar, use a mesma combinação nas duas implantações.
2. Selecione PostgreSQL **15** nos dois projetos. É a mesma versão principal de `postgres:15-alpine` usada pelo Compose e pelos testes de contrato. O Neon gerencia a versão menor, e ambas as APIs usam EF Core 10 com o provider Npgsql 10.
3. No primeiro projeto, crie o banco `taskmgr_mvc`. No segundo, crie `taskmgr_clean`. Use proprietários e senhas distintos por projeto. Guarde as conexões diretas dos proprietários no gerenciador de senhas para migrations e preparação privada.
4. Em cada banco, no editor SQL ou por `psql` via conexão direta do proprietário, crie uma role de execução própria via SQL, fora do grupo de administração do Neon. No `psql`, `\password taskmgr_app` solicita o segredo sem colocá-lo no histórico SQL. Use uma senha diferente em cada projeto. Execute no banco correto:

```sql
CREATE ROLE taskmgr_app LOGIN;
GRANT CONNECT ON DATABASE taskmgr_mvc TO taskmgr_app;
GRANT USAGE ON SCHEMA public TO taskmgr_app;
```

No Clean, substitua o nome do banco por `taskmgr_clean`. No `psql`, execute `\password taskmgr_app` após criar a role. Evite criar a role de runtime pelo botão de roles da interface se isso conceder privilégios de administração. [Versões do PostgreSQL](https://neon.com/docs/postgresql/postgres-version-support) · [Conexões e pool](https://neon.com/docs/connect/connection-pooling) · [TLS no Neon](https://neon.com/docs/connect/connect-securely)

## 3. Aplicar migrations com conexão direta

Use o SDK `10.0.401` do repositório e instale o CLI EF Core `10.0.10` em um diretório à parte se precisar. Monte strings Npgsql com `Host=HOST_DIRETO;Port=5432;Database=BANCO;Username=PROPRIETARIO;Password=SENHA;SSL Mode=VerifyFull;Pooling=false`. Use um terminal confiável com histórico desabilitado e uma sessão por banco. As factories esperam variáveis diferentes. Estes comandos supõem que `dotnet ef` esteja no PATH e que `MVC_DIRECT` e `CLEAN_DIRECT` venham de fonte privada.

```bash
mvc=src/TaskManager.MVC/TaskManager.MVC.API
clean=src/TaskManager.CleanArch

ConnectionStrings__TaskManager="$MVC_DIRECT" dotnet ef database update \
  --project "$mvc" --startup-project "$mvc"

TASKMANAGER_CONNECTION_STRING="$CLEAN_DIRECT" dotnet ef database update \
  --project "$clean/TaskManager.CleanArch.Infrastructure" \
  --startup-project "$clean/TaskManager.CleanArch.WebAPI"
```

As migrations já incluem o catálogo padrão de status. Execute uma arquitetura por vez e confira a tabela `"__EFMigrationsHistory"` antes de publicar. Em cada banco, depois das migrations, conceda à role de execução acesso apenas às tabelas usadas pela aplicação. Repita o grant quando houver tabelas novas necessárias ao runtime.

```sql
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE
  "AspNetRoles", "AspNetRoleClaims", "AspNetUsers", "AspNetUserClaims",
  "AspNetUserLogins", "AspNetUserRoles", "AspNetUserTokens",
  "Projetos", "Responsaveis", "StatusTarefa", "Tarefas"
  TO taskmgr_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO taskmgr_app;
```

A publicação no Render pressupõe o esquema aplicado. A inicialização normal das APIs verifica os papéis existentes, e o Render verifica `/health/live` sem consultar o Neon continuamente. Use `/health` sob demanda para verificar o banco. [Health checks do Render](https://render.com/docs/health-checks)

## 4. Preparar contas e dados com uma API local privada

Execute a API MVC localmente, vinculada apenas a loopback, com a string direta de seu banco em `ConnectionStrings__TaskManager`. Em uma sessão separada, repita com a API Clean e sua string direta. As duas sessões usam `ASPNETCORE_ENVIRONMENT=Production`, `Deployment__Render=false`, `GestorInicial__Nome=Gestor temporário`, `GestorInicial__Email=gestor@example.test`, `GestorInicial__Senha` forte e temporária e as três variáveis `Jwt__*` abaixo com valores gerados só para o bootstrap privado. Cada execução inicia os papéis e cria o Gestor temporário por meio do Identity. Use o mesmo terminal com as variáveis configuradas, sem importar segredos em arquivos versionados:

```bash
dotnet run --project "$mvc" --no-launch-profile --urls http://127.0.0.1:5129
# Em outra sessão, usando a conexão CLEAN_DIRECT
dotnet run --project "$clean/TaskManager.CleanArch.WebAPI" --no-launch-profile --urls http://127.0.0.1:5278
```

Com as APIs prontas, execute de outro terminal. Informe as senhas solicitadas. Pode usar o mesmo e-mail fictício e senhas distintas para MVC e Clean. O script cria uma conta Usuário, um projeto fictício e duas tarefas atribuídas a ela em cada banco. Execute uma vez por banco vazio. Se interromper no meio, confira as contas e o projeto pelo fluxo privado e complete os registros faltantes antes de prosseguir.

```bash
python3 deployment/check_demo.py seed http://127.0.0.1:5129 banca@example.test
python3 deployment/check_demo.py seed http://127.0.0.1:5278 banca@example.test
```

Pare as duas APIs privadas e desative todas as contas Gestor nos bancos dedicados **antes de expor os serviços**. O JWT das APIs revalida a conta no banco, portanto a desativação também bloqueia tokens anteriores. Em cada banco execute como proprietário:

```sql
BEGIN;
UPDATE "Responsaveis" AS p
SET "Ativo" = false
WHERE p."UsuarioId" IN (
  SELECT ur."UserId" FROM "AspNetUserRoles" ur
  JOIN "AspNetRoles" r ON r."Id" = ur."RoleId" WHERE r."Name" = 'Gestor'
);
UPDATE "AspNetUsers" AS u
SET "Ativo" = false, "PasswordHash" = NULL
WHERE u."Id" IN (
  SELECT ur."UserId" FROM "AspNetUserRoles" ur
  JOIN "AspNetRoles" r ON r."Id" = ur."RoleId" WHERE r."Name" = 'Gestor'
);
COMMIT;
```

Confirme que a conta Gestor recebe 401 e que a conta da banca lista o projeto e edita as tarefas atribuídas. Envie as credenciais Usuário em canal privado. Criação de projetos e tarefas e administração de contas continuam exclusivas de Gestor pelo contrato. Depois da banca, desative também as contas de demonstração.

## 5. Provisionar as APIs no Render

No workspace Hobby, selecione **New → Blueprint**, conecte o repositório pelo GitHub App e selecione `main` e o arquivo `render.yaml`. Revise os dois Web Services com plano **Free**, Docker, a mesma região e **After CI Checks Pass**. O primeiro deploy de provisionamento é uma ação manual e deve usar um SHA já aprovado pelo CI. O Render aguarda todos os checks do commit. Se o backup Azure existente falhar, verifique sua configuração. Se esse check estiver indisponível, use publicação manual depois de confirmar o CI científico do SHA. Para um repositório privado sem proteção de branch, mude o Blueprint antes de aplicar para `autoDeployTrigger: off` em ambos e faça os deploys manualmente após conferir o SHA. [Blueprint](https://render.com/docs/blueprint-spec) · [Integração com CI no Render](https://render.com/docs/deploys)

| Variável no Render | Valor |
| --- | --- |
| `ASPNETCORE_ENVIRONMENT`, `Deployment__Render` | `Production`, `true` via Blueprint |
| `PORT` | Automática do Render, com padrão 10000 na imagem |
| `ConnectionStrings__TaskManager` | String Npgsql do banco correspondente utilizando a role de execução e o host `-pooler` |
| `Jwt__Emissor`, `Jwt__Audiencia` | Valores distintos via Blueprint |
| `Jwt__ChaveSecreta` | Segredo independente gerado pelo Blueprint em cada API. Se configurar manualmente, use `openssl rand -hex 32` uma vez por serviço |
| `Cors__AllowedOrigins__0` | Origem final `https://…vercel.app` sem barra final |
| `Cors__AllowedOrigins__1`, etc. | Outras origens HTTPS exatas, somente se autorizadas |
| `Jwt__DuracaoEmMinutos` | Opcional apenas na Clean, padrão 30 minutos. A MVC já usa 30 minutos no código |
| `DOTNET_gcServer`, `Logging__LogLevel__Default` | `0` e `Warning` via Blueprint |

Use a origem prevista da Vercel no provisionamento e ajuste-a assim que confirmar o endereço final. A imagem atende por HTTP interno na porta fornecida em `PORT`. O Render fornece HTTPS, termina TLS na borda e redireciona HTTP público. Gere as strings de execução a partir de [`.env.render.example`](../deployment/.env.render.example), alterando host, banco e credenciais por arquitetura. Use `SSL Mode=VerifyFull`, mínimo de 0, máximo de 5 e descarte de conexões ociosas após 60 s. Evite habilitar logs de parâmetros Npgsql, dados sensíveis do EF ou diagnóstico detalhado em produção. O limite de login permite 15 tentativas a cada 30 s por instância, compartilhadas pelos visitantes. O corpo das requisições é limitado a 64 KiB no modo Render. [Web services e HTTPS](https://render.com/docs/web-services)

## 6. Publicar a SPA na Vercel

1. Importe o repositório pessoal no plano **Hobby**, com branch de produção `main`, **Root Directory** `src/TaskManager.Web`, preset **Vite**, Node.js **24.x** e variáveis de sistema expostas ao build. O build é `npm run build` e publica `dist`. O `vercel.json` contém o fallback SPA e habilita deploy Git somente para `main`.
2. No escopo **Production**, configure `VITE_API_MVC_URL` e `VITE_API_CLEAN_URL` com as origens HTTPS dos dois serviços Render, conforme [`.env.production.example`](../src/TaskManager.Web/.env.production.example). O Vite incorpora esses endereços ao bundle. Guarde os segredos somente no Render ou no gerenciador de senhas.
3. Confira o domínio real da Vercel e ajuste o CORS nas duas APIs se necessário. Para mudança de URL de API, altere a variável da Vercel e faça um novo build. Aliases e URLs de preview só têm acesso a CORS se forem configurados explicitamente.
4. Em atualizações com promoção manual, desative **Auto-assign Custom Production Domains** e confira o CI do SHA antes de **Promote to Production**. Se não houver proteção para a URL gerada pelo build, use deploy manual após o CI em vez de depender dessa URL como ambiente privado.

[Vite e SPA na Vercel](https://vercel.com/docs/frameworks/frontend/vite) · [Integração com Git](https://vercel.com/docs/git) · [Promoção](https://vercel.com/docs/deployments/promoting-a-deployment)

## 7. Validar e operar

Preencha as variáveis de [`.env.smoke.example`](../deployment/.env.smoke.example) no terminal e execute:

```bash
python3 deployment/check_demo.py smoke
```

O smoke test verifica TLS, saúde, conexão com o banco, CORS, autenticação, restrição a Gestor, leitura de projetos, tarefas, isolamento entre os JWTs e fallback SPA. Em um horário reservado, `--write` edita e restaura a descrição fictícia na tarefa “Revisar a documentação”, incrementando a versão para validar a escrita real. Se a restauração competir com uma edição da banca, confira a descrição antes de repetir. A opção `--local-http` serve para rodar contra APIs Docker em loopback.

No navegador, abra a URL da Vercel numa janela privada. Entre na Clean, abra as tarefas do projeto e edite uma tarefa atribuída. Troque para MVC, confirme que a primeira sessão MVC exige login e que a edição da Clean não aparece na MVC. Volte à Clean e confira a sessão isolada na mesma aba. Recarregue uma URL de projeto para verificar o fallback direto. A indicação de arquitetura fica no login e no cabeçalho. Aguarde o primeiro acesso das APIs após inatividade e repita o login manualmente se houver erro temporário.

Para validar localmente os builds das APIs, execute da raiz:

```bash
docker build -f src/TaskManager.MVC/Dockerfile -t taskmgr-mvc .
docker build -f src/TaskManager.CleanArch/Dockerfile -t taskmgr-clean .
```

Rode os contêineres com `--memory 512m --cpus 0.1` para verificar a inicialização em condições restritas, mapeando a porta apenas em loopback. Use PostgreSQL 15 descartável com os bancos separados, migrations e dados fictícios. O ambiente de desenvolvimento convencional continua documentado em [configuração local](configuracao-local.md). Verifique memória da implantação gratuita pelos painéis apenas para operação da demonstração.

## 8. Atualização, reversão e problemas comuns

- **Atualização.** Abra PR para `main`, espere o CI e revise a configuração de ambas as APIs. Faça backup direto dos dois bancos antes de alterar o esquema. Para migrations incompatíveis com a versão em execução, pause auto deploy, planeje janela e aplique a migration revisada antes de publicar o código que a requer. Após o deploy rode o smoke test, registre o SHA e reative o auto deploy se aplicável.
- **Rollback.** Use o deploy anterior no Render e **Instant Rollback** na Vercel. No Hobby, use a implantação imediatamente anterior. Valide a compatibilidade do esquema e das variáveis com o SHA restaurado e rode o smoke test. Um rollback de aplicação mantém o banco como está. Se a alteração de schema impedir a volta, use migration de correção ou restaure um backup testado de cada banco. Abra PR de reversão em `main` para sincronizar GitHub e produção, e confira os gatilhos automáticos depois da reversão. [Rollback no Render](https://render.com/docs/rollbacks) · [Rollback na Vercel](https://vercel.com/docs/instant-rollback)
- **API demora ou responde 5xx no primeiro login.** O Render pode levar cerca de um minuto para retomar. O Neon também suspende o compute ocioso. Confira `/health/live` e teste `/health` sob demanda. Em caso de falha persistente, confira a região, a porta, a string Npgsql, a role, a cadeia TLS e se as migrations foram aplicadas no banco correto.
- **401, 403 ou 429.** Confira arquitetura, senha, conta ativa e emissão do JWT. Use uma conta Usuário para editar tarefas atribuídas. Aguarde a janela de 30 segundos após 429. Ao rotacionar um JWT, entre novamente na arquitetura correspondente.
- **Falha de CORS ou roteamento.** Confirme o domínio da Vercel e o URL público da API no build. Compare `Origin` exato e verifique `OPTIONS /auth/login`; para URL de projeto com 404, confira a raiz e o arquivo `vercel.json`.
- **Build ou promoção não inicia.** Confirme SHA, status do CI, acesso do GitHub App, configuração de branch e autor associado à conta Hobby da Vercel. Ao ver falha de ambiente no build, confira as duas origens HTTPS distintas. Veja os limites do build pipeline antes de repetir a implantação.

## 9. Custos e limites

| Plataforma | Custo esperado | Limites relevantes |
| --- | --- | --- |
| Vercel Hobby | R$ 0 | Uso pessoal não comercial, 100 GB de Fast Data Transfer, 6.000 min de build por mês, 100 deploys por dia e 45 min por build |
| Render Hobby e 2 Web Services Free | R$ 0 | 0,1 CPU e 512 MB por serviço, 750 h mensais compartilhadas, suspensão após 15 min ociosos, filesystem efêmero. Workspace Hobby novo inclui 5 GB de saída e 500 min padrão de build |
| Neon Free, 2 projetos | R$ 0 | Por projeto, 100 CU-h/mês, 1 GB de armazenamento, 5 GB de saída e scale-to-zero após cerca de 5 min |
| GitHub Free | R$ 0 | CI existente em runner padrão para repositório público. Em repositório privado confira a franquia de minutos e a disponibilidade de proteção de branch |

O total previsto é **R$ 0/mês** para uso intermitente dentro das cotas. Duas APIs ativas continuamente consumiriam até 1.488 h num mês de 31 dias, acima da franquia compartilhada. Confira os limites efetivos do workspace e mantenha as opções de cobrança adicional desabilitadas, sem cadastrar meio de pagamento no Render. Ao esgotar franquias, podem ocorrer suspensão de serviços ou bloqueio de builds. Os endereços padrão das plataformas incluem HTTPS. Este ambiente não produz resultados comparativos para o TCC sem experimentos controlados.

[Vercel Hobby](https://vercel.com/docs/plans/hobby) · [Limites Vercel](https://vercel.com/docs/limits) · [Render Free](https://render.com/docs/free) · [Render Hobby](https://render.com/docs/new-workspace-plans) · [Pipeline de build Render](https://render.com/docs/build-pipeline) · [Neon Free](https://neon.com/pricing)

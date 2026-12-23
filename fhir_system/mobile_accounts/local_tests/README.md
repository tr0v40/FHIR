# Etapa 05 — testes na instância local

A execução exige autorização específica para conexão ao banco de manutenção
local, criação e remoção do banco temporário, migrations e testes nesse banco.
Os comandos não iniciam serviços. Não usar o lançador da Etapa 04 nem
`manage.py test` para este fluxo.

## Pré-requisitos

- Windows com PostgreSQL 17 já em execução em `127.0.0.1:5432`.
  O executor confere o processo que escuta nessa porta com PowerShell.
- Banco de manutenção `postgres` distinto do banco de desenvolvimento.
- Papel PostgreSQL local exclusivo `telix_mobile_runner` com LOGIN, CREATEDB
  e acesso a `postgres`. Sem SUPERUSER, CREATEROLE, REPLICATION ou BYPASSRLS.
  Não atribuir permissões nos objetos de desenvolvimento. O executor não cria
  nem modifica papéis. A senha é solicitada no terminal.
- Ambiente virtual `fhir_system/venv` e terminal sem `DJANGO_SETTINGS_MODULE`
  ou variáveis `PG*`. Nenhuma configuração do site é carregada.
  A porta é fixa. Uma variável `POSTGRES_PORT` divergente impede a execução.

## PowerShell na raiz do repositório

Após autorização, escolher uma das opções abaixo. Cada chamada cria
um banco diferente. A opção `all` já inclui todas as suítes.

~~~powershell
$python = '.\fhir_system\venv\Scripts\python.exe'
$executor = '.\fhir_system\mobile_accounts\local_tests\run.py'

& $python -I -B $executor test50
& $python -I -B $executor regression
& $python -I -B $executor baseline
& $python -I -B $executor accounts
& $python -I -B $executor home
& $python -I -B $executor v4
& $python -I -B $executor v2
& $python -I -B $executor research
& $python -I -B $executor filters
& $python -I -B $executor all
~~~

O executor aguarda 50, 5, 55, 30, 8, 13, 13, 13, 14 ou 146 testes, respectivamente.
A suíte [filters](../../api/mobile/FILTROS.md) cobre a lista unificada e está incluída em `all`.
A suíte
`accounts` usa e-mail em memória. Conferir o código de
saída, falhas, testes ignorados e a confirmação de remoção do banco.

## Limites e limpeza

A conexão de manutenção usa somente `postgres`, fora do Django. O banco
`test_telix_mobile_<32 caracteres hexadecimais>` nasce de `template0`.
O Django recebe apenas esse banco. Cada conexão verifica o servidor,
o banco, o papel, o proprietário, o OID e o esquema. As quatro migrations
mobile são aplicadas de verdade. O registro inicial do aplicativo não é
criado automaticamente, pois há testes que exercitam a configuração ausente.

Os modelos atuais do `core` são sincronizados após a criação de `auth_user`.
A suíte não reproduz as conversões de dados e o SQL manual de `0061` a
`0064`, nem depende do import histórico de `multiselectfield` em `0114`.
Ela não valida a evolução histórica do esquema clínico.

Se a criação falhar, o executor não reutiliza nem remove bancos existentes.
Ao finalizar, tenta excluir exclusivamente o banco criado pela chamada,
após reconfirmar servidor, nome, proprietário e OID. Não encerra conexões
de terceiros. Uma interrupção abrupta ou uma conexão aberta pode deixar
um banco residual. Em tal caso, registrar o nome informado e revisar a
limpeza separadamente. Nunca remover bancos por prefixo.

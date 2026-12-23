# Laboratório PostgreSQL do Telix Mobile

Este diretório não participa da inicialização normal do projeto. O lançador
usa os executáveis do PostgreSQL 17 em `C:\Program Files\PostgreSQL\17\bin`,
um diretório novo em `%LOCALAPPDATA%\TelixMobile\lab-pg17` e TCP somente
em `127.0.0.1:55432`. Não usa o serviço do Windows, Docker, SQLite,
`manage.py`, configurações do site, arquivos de credenciais ou backups.

## Autorizações e escopo

Os comandos abaixo são instruções para uma execução futura em terminal
interativo local. Confirmar previamente o ambiente, o banco e as operações
autorizadas. Autorizar leitura não permite aplicar migrations. A execução
dos testes inclui criação de esquema, migrations, escrita de dados fictícios,
limpeza de tabelas e remoção do esquema temporário.

| Ação | Destino e efeito |
| --- | --- |
| `preflight` | Somente arquivos de programas e metadados de pacotes. Não testa conexão. |
| `init` | Cria um cluster PostgreSQL novo. Recusa diretório já existente. |
| `start` e `stop` | Iniciam e encerram apenas o processo dedicado com pg_ctl. |
| `provision` | Conecta ao banco de manutenção `postgres` **do cluster novo**, verifica a identidade e cria dois bancos e dois papéis. |
| `check` e `plan` | Consultam `telix_mobile_dev` como `telix_dev_app`. Sem gravar migrations. |
| `migrate` | Grava o esquema de desenvolvimento em `telix_mobile_dev`. |
| `test50`, `regression`, `all` | Usam apenas `telix_mobile_test` como `telix_test_app`. Não exigem migração prévia do banco de desenvolvimento. |

## PowerShell na raiz do repositório

Usar uma conta Windows comum e uma sessão sem `DJANGO_SETTINGS_MODULE`.
O ambiente virtual do projeto deve ter um Python funcional e compatível com
suas extensões nativas. A instalação encontrada usa Python 3.10 de 64 bits.
Não combinar o driver cp310 com Python 3.11. O código abaixo pressupõe que o
interpretador do ambiente virtual esteja funcionando.

```powershell
$python = '.\fhir_system\venv\Scripts\python.exe'
$lab = '.\fhir_system\mobile_accounts\isolated\lab.py'
& $python -I -B $lab preflight
```

Para validar apenas a lógica das proteções, sem Django, driver ou banco,
pode-se usar o Python 3.11 local com a biblioteca padrão.

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -I -S -B .\fhir_system\mobile_accounts\isolated\guard_checks.py -v
```

### Inicialização única, após autorização

Executar uma linha por vez e interromper se houver qualquer erro. Reservar
a porta 55432 para o laboratório. Se estiver ocupada, não interromper o
serviço existente nem redirecionar o Django para outro servidor.

```powershell
& $python -I -B $lab init
& $python -I -B $lab start
& $python -I -B $lab provision
```

O primeiro comando solicita uma nova senha para `telix_lab_admin`.
O provisionamento solicita essa senha e, em seguida, senhas novas e
distintas para `telix_dev_app` e `telix_test_app`, nessa ordem.
Não reutilizar credenciais de outros ambientes. As senhas são digitadas
nos prompts, fora da linha de comando. O administrador de inicialização
não é uma conta Django. Nenhum usuário dos bancos da aplicação tem
privilégio de superusuário, criação de bancos ou criação de papéis.

Em caso de inicialização ou provisionamento parcial, não apagar o diretório
e não repetir o provisionamento indiscriminadamente. Em sessões posteriores
usar apenas `start` se o laboratório estiver parado.

### Modelo e migrations, após autorização de acesso ao desenvolvimento

```powershell
& $python -I -B $lab check
& $python -I -B $lab plan
```

`check` executa as verificações do Django e compara os modelos do aplicativo
mobile às migrations com `makemigrations --check --dry-run`. `plan` apresenta
o plano de `mobile_accounts` e suas dependências pendentes. Após autorização
específica para gravar no banco de desenvolvimento:

```powershell
& $python -I -B $lab migrate
```

O comando cria primeiro a estrutura de autenticação para a chave estrangeira
de `LoginSecurity`. Aplica as migrations reais do Django, DRF e
`mobile_accounts` e sincroniza os modelos atuais de `core` sem executar
as migrations históricas de dados clínicos. Mostra ao final as três
migrations mobile. Nenhum comando cria configurações, grupos ou autorizações
mobile permanentes. A manutenção do histórico clínico não faz parte desta suíte.

### Testes, após autorização específica para o banco de testes

```powershell
& $python -I -B $lab test50
& $python -I -B $lab regression
```

Como alternativa para executar as duas seleções juntas:

```powershell
& $python -I -B $lab all
```

`test50` seleciona os quatro módulos originais e exige a descoberta de 50
testes. `regression` seleciona os cinco cenários adicionais. Revisar o
resultado incluindo testes ignorados, especialmente a concorrência com
`select_for_update`. A integração recebe uma conta fictícia sem permissão.
O cenário verifica a distinção entre credencial recusada (401) e credencial
válida sem autorização para o recurso (403), sem ler dados clínicos.

A suíte usa o backend web real, os modelos, o Admin mobile, as rotas mobile
e as de integração. Não reproduz o site completo, seus templates personalizados
ou seu roteamento. Cada execução recebe um esquema aleatório exclusivo no
banco de testes. A remoção normal afeta apenas o esquema criado nessa execução.
Uma interrupção abrupta pode deixar um esquema residual, que não será reutilizado.
O lançador recusa outros módulos, parâmetros livres, execução paralela do
runner e reutilização de banco pelo mecanismo padrão do Django.

### Encerramento

```powershell
& $python -I -B $lab stop
```

O encerramento preserva os dois bancos locais. Não há registro de serviço,
remoção de bancos nem alteração do serviço PostgreSQL preexistente.

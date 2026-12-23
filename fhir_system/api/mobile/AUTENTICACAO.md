# Autenticação Telix Mobile v1

O cliente deve usar HTTPS e aceitar JSON. As rotas originais mantêm os métodos e
os campos de sucesso. As respostas usam `Cache-Control: no-store`.

| Método e caminho sob `/api/mobile/v1/` | Acesso | Resposta 200 |
| --- | --- | --- |
| `GET health/` | Público, inclusive em manutenção | `application`, `api_version`, `status` igual a `online`, `message` |
| `POST auth/login/` | `username`, `password` e, opcionalmente, `device_id` | `status`, `token`, `token_type` igual a `Token`, `user` |
| `GET auth/me/` | Sessão mobile | `status`, `user` |
| `GET home/` | Sessão mobile | `application`, `api_version`, `status`, `data` com as mesmas listas de condições e tratamentos |
| `POST auth/logout/` | Sessão mobile, inclusive em manutenção | `status`, `message` |

O objeto `user` mantém `id`, `username`, `first_name` e `last_name`.
O login não cria usuários, perfis, grupos ou configurações.
Contas criadas no aplicativo usam o e-mail no campo `username`. Contas
preexistentes continuam usando o nome de usuário Django.

## Cadastro e recuperação

Enviar JSON por POST, sem autenticação, sob `/api/mobile/v1/auth/`. Campos
desconhecidos são recusados. Os marcadores entre ângulos representam dados
que o aplicativo deve preencher. Nunca gravar senhas ou tokens nos logs.

### `register/`

```json
{
  "full_name": "Pessoa Fictícia",
  "email": "pessoa@example.invalid",
  "phone": "+12025550123",
  "password": "<senha>",
  "password_confirm": "<repetição da senha>",
  "terms_accepted": true,
  "terms_version": "1.0",
  "privacy_acknowledged": true,
  "privacy_version": "1.0",
  "email_marketing_opt_in": false,
  "whatsapp_marketing_opt_in": false
}
```

Os dois consentimentos de marketing são opcionais e começam desativados.
Os dois aceites obrigatórios devem ser booleanos verdadeiros. As versões
são identificadores de até 30 caracteres, informados pelo cliente e
registrados com a hora do servidor. Não há catálogo de versões no backend.
O nome admite até 150 caracteres, o telefone exige prefixo internacional e
8 a 15 dígitos. A senha exige 8 a 128 caracteres e os validadores do Django.
E-mail e telefone não podem ser reutilizados por novos perfis do aplicativo.

### `email/resend/` e `password/reset/request/`

```json
{"email":"pessoa@example.invalid"}
```

O cadastro e essas duas solicitações retornam HTTP 202, inclusive em casos
de duplicidade ou conta inelegível. A resposta não garante a entrega.

```json
{"status":"success","message":"Se a solicitação for elegível, enviaremos instruções por e-mail."}
```

### `email/confirm/`

```json
{"email":"pessoa@example.invalid","token":"<token recebido por e-mail>"}
```

HTTP 200 retorna `{"status":"success","message":"E-mail confirmado."}`.
Não inicia sessão. Cadastro público é aprovado automaticamente somente se
a política ainda for pública e estiver habilitada na confirmação.
Cadastros sujeitos a revisão continuam exigindo aprovação administrativa.

### `password/reset/confirm/`

```json
{
  "email": "pessoa@example.invalid",
  "token": "<token de recuperação>",
  "new_password": "<nova senha>",
  "new_password_confirm": "<repetição da nova senha>"
}
```

HTTP 200 retorna `{"status":"success","message":"Senha mobile alterada."}`.
Todas as sessões anteriores da conta são revogadas. A recuperação atende
somente contas exclusivas do aplicativo, confirmadas, aprovadas e autorizadas.
As demais contas mantêm seus fluxos de recuperação originais.

### Limites e erros

- Token de confirmação válido por 30 minutos e de recuperação por 15.
  Cada nova emissão substitui a anterior da mesma finalidade. Cinco erros
  invalidam o token. A confirmação bem-sucedida consome o token.
- Por operação, janela de 15 minutos com 30 pedidos por endereço de origem,
  três por e-mail para cadastro ou emissão e dez por e-mail para consumo.
- HTTP 400 indica `invalid_request`, `invalid_consent`, `weak_password` ou
  `invalid_challenge`. HTTP 403 com `registration_disabled` bloqueia o cadastro.
  HTTP 429 inclui `Retry-After`. Manutenção ou configuração indisponível retorna 503.
- O Django envia o e-mail após a confirmação da transação. A fila em memória
  é limitada e não persiste após reinício. Em caso de falha, solicitar reenvio.

## Migração do cliente

- Descartar o token legado do aplicativo e pedir novo login. Tokens antigos do
  DRF podem continuar válidos nas integrações. A etapa mobile não os altera.
- Guardar o token opaco completo no armazenamento seguro do sistema e enviar
  `Authorization: Token <token>`. O tamanho mudou. Cookies web não autenticam.
- Enviar, se disponível, um `device_id` aleatório e estável por instalação,
  com 1 a 128 caracteres. Evitar telefone, e-mail, IMEI e outros dados pessoais.
  O identificador serve para substituir a sessão anterior da mesma conta e
  instalação. Ele não comprova a posse do dispositivo. Sem esse campo cada
  login cria uma sessão separada.
- O token expira sete dias após a emissão, sem renovação automática.
  Logout revoga apenas a sessão apresentada. O aplicativo deve apagar a cópia
  local. Para obter outro token é necessário um novo login.

## Erros

As respostas de erro das views têm `status` igual a `error`, `code`,
`message` e `detail`. As duas mensagens são iguais. A validação do
serializer passa a devolver os erros de campos dentro de `errors`.
A API oferece exclusivamente JSON. Um cliente que aceitar apenas HTML recebe 406.

| HTTP | Código | Tratamento |
| --- | --- | --- |
| 400 | `invalid_request` | Revisar dados e, quando presente, `errors`. |
| 401 | `invalid_credentials` | Revisar usuário e senha. |
| 401 | `invalid_session` | Descartar token ausente, inválido, expirado ou revogado e solicitar login. |
| 403 | `access_denied` | Encerrar o acesso local. A autorização precisa ser restabelecida. |
| 404, 405, 406, 415 | `not_found`, `method_not_allowed`, `not_acceptable`, `unsupported_media_type` | Verificar recurso, método ou formato. |
| 429 | `too_many_attempts` | Aguardar os segundos informados em `Retry-After`. |
| 503 | `maintenance`, `access_unavailable` | Tentar mais tarde. Preservar o token. |
| 500 | `internal_error` | Falha interna sem detalhes técnicos na resposta. |

## Regras no servidor

A liberação depende do registro de configuração de chave 1, de modo conhecido,
identidade válida, grupo `TELIX_MOBILE_ACCESS`, perfil
`APPROVED` e confirmação válida do endereço atual. Sem configuração ou com
modo desconhecido o acesso fica indisponível. O health indica disponibilidade
da rota e não consulta o banco. O logout pode revogar uma sessão válida mesmo
sem configuração.

`RESTRICTED`, `APPROVAL_REQUIRED` e `PUBLIC` são políticas de cadastro.
Todas exigem as mesmas condições de acesso para a autenticação por senha.
O usuário Django legado deve estar ativo com senha utilizável. Para novas
contas, o usuário Django permanece inativo, sem senha utilizável e sem
privilégios. O hash de senha fica exclusivamente no perfil mobile.

A migration 0002 depende da 0001 e não preenche confirmações antigas.
Uma nova confirmação comprovada deve gravar `email_verified_at` por
`MobileUserProfile.save()` com o endereço confirmado. A gravação vincula
a confirmação ao usuário e endereço por HMAC. Uma data legada isolada é
insuficiente. Mudanças da chave de assinatura usada pelo Django invalidam os
hashes mobile, inclusive o vínculo de confirmação.

Salvar um bloqueio pelo perfil revoga suas sessões na mesma transação.
A API revalida o acesso no login com senha correta e nas operações protegidas.
Detectar perda de grupo, inativação, perda de aprovação ou de confirmação
revoga as sessões do perfil. A troca de senha invalida as sessões emitidas
com a credencial anterior. Alterações externas ao perfil e operações em
lote que ignoram `save()` são vistas na revalidação. Uma perda temporária
de permissão revertida entre duas verificações pode passar despercebida.

A janela de login é de 15 minutos por chave. A API reserva até cinco tentativas
por nome de usuário e até 100 por endereço de origem. Senha correta limpa o
contador do nome se não houver tentativa posterior. O limite do endereço
inclui sucessos. A origem vem de `REMOTE_ADDR` e não de cabeçalhos enviados
pelo cliente. Conferir o endereço efetivo atrás de proxies antes da ativação
para evitar que vários clientes compartilhem o mesmo limite.

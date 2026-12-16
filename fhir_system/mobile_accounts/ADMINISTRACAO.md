# Administração do Telix Mobile

## Preparação

A migration `0003_mobile_administration` depende de `0002_mobile_security`.
Ela adiciona o responsável pela configuração, o estado anterior ao bloqueio,
as permissões de perfil e o histórico administrativo. Não concede permissões
a contas ou grupos.

A migration `0004_mobile_signup` separa as credenciais das novas contas do
aplicativo e cria os tokens temporários. Os perfis anteriores permanecem
legados. A coluna Origem da conta identifica cada fluxo. Não ativar o usuário
Django de uma conta exclusiva do aplicativo nem atribuir senha web a ele.

Depois das migrations, o comando Django `init_mobile_settings` cria o registro
de chave 1 em modo restrito, com cadastro, biometria e manutenção desligados.
A restrição de chave já existe na migration inicial. O comando registra a
inicialização como evento de sistema sem administrador humano e preserva
qualquer configuração já existente, inclusive a data de atualização.
A aplicação não inicializa dados ao iniciar nem ao atender requisições.

A aplicação de migrations e a execução do comando de inicialização dependem
de autorização específica para o banco, ambiente e operação.

## Permissões

Usar contas administrativas ativas da equipe do Django Admin. Conceder
apenas as permissões necessárias do aplicativo `mobile_accounts`.

| Permissão | Finalidade |
| --- | --- |
| `view_mobileaccesssettings` | Consultar a configuração |
| `change_mobileaccesssettings` | Editar a configuração com motivo obrigatório |
| `view_mobileuserprofile` | Consultar perfis e habilitar o uso das ações permitidas |
| `approve_mobileuserprofile` | Aprovar perfis pendentes ou recusados |
| `reject_mobileuserprofile` | Recusar perfis pendentes |
| `block_mobileuserprofile` | Bloquear apenas no aplicativo |
| `reactivate_mobileuserprofile` | Remover o bloqueio e recuperar o estado anterior |
| `revoke_sessions_mobileuserprofile` | Revogar sessões sem mudar o estado do perfil |
| `export_operational_mobileuserprofile` | Exportar dados operacionais |
| `export_email_mobileuserprofile` | Exportar endereços autorizados |
| `export_whatsapp_mobileuserprofile` | Exportar números autorizados |
| `view_mobileadminevent` | Consultar o histórico administrativo |

Cada ação ou exportação exige a permissão de consulta do perfil e a permissão
da operação. A edição direta, criação e exclusão de perfis ficam indisponíveis.
O grupo `TELIX_MOBILE_ACCESS` continua sendo uma condição independente para
login. Não atribuir as permissões administrativas a esse grupo.

## Operação no Django Admin

Em **Configurações do aplicativo**, editar a política de cadastro, as opções de
cadastro e biometria ou o modo manutenção. Informar o motivo. Se outro
administrador tiver salvado uma alteração, recarregar e revisar a configuração.

Em **Usuários Telix Mobile**, pesquisar, filtrar e selecionar os perfis.
Escolher a ação, informar o motivo sem dados pessoais, clínicos ou credenciais
e executar. Para todas as páginas, usar a seleção de todos os resultados
filtrados do Admin. O lote inteiro é cancelado se um dos perfis for incompatível
com a transição ou se a gravação do histórico falhar.

- Aprovar grava responsável e data. A confirmação de e-mail é independente.
  Em contas exclusivas do aplicativo, o grupo é atribuído quando ambas as
  condições forem atendidas. O grupo deve permanecer sem permissões Django.
  Bloqueio e rejeição removem esse vínculo e invalidam os tokens pendentes.
  Contas preexistentes continuam com o grupo gerenciado separadamente.
- Bloquear preserva o estado de origem e o acesso web. A aprovação direta
  de perfis bloqueados é proibida.
- Reativar recupera o estado anterior. Bloqueios legados sem estado conhecido
  voltam para avaliação. A reativação exige outro login para acessar o aplicativo.
- Toda transição revoga as sessões mobile que ainda não tenham sido revogadas.
  A contagem no Admin considera somente sessões não revogadas e não expiradas.
  A validação completa da autorização ocorre a cada uso da sessão.
- O histórico de transições contém responsável, usuário, motivo, horário,
  estado anterior e novo estado. A contagem de sessões sem revogação no evento
  inclui eventuais sessões já expiradas. O histórico das exportações contém
  responsável, finalidade, motivo e quantidade de linhas, sem copiar os contatos.

## Exportações

O arquivo operacional contém identificação, contatos, aprovação, confirmação,
datas, número de sessões e indicadores de consentimento. A autorização para
exportação operacional não confere autorização para enviar comunicações.

As listas de comunicação incluem apenas o contato do canal selecionado.
Exigem perfil aprovado e consentimento específico. Contas legadas exigem
usuário Django ativo. Contas exclusivas exigem identidade mobile válida e
confirmação do endereço atual. A lista de e-mail sempre exige confirmação
e a de WhatsApp exige telefone internacional válido. Contatos repetidos
aparecem uma só vez por arquivo.

O CSV usa UTF-8 com BOM e ponto e vírgula. Os campos são delimitados por
aspas duplas. Caracteres de controle são substituídos por espaços e valores
com prefixo de fórmula recebem um apóstrofo inicial, inclusive telefones
iniciados por `+`. Importar contatos como texto e preservar o arquivo original.

## Configuração pública

`GET /api/mobile/v1/settings/` aceita consulta sem autenticação e retorna
JSON sem cache. Exemplo para cadastro com aprovação administrativa habilitado.

```json
{
  "status": "success",
  "data": {
    "registration_enabled": true,
    "approval_required": true,
    "biometric_enabled": true,
    "maintenance_mode": false
  }
}
```

Acesso restrito ou cadastro desligado desabilita os dois indicadores de
cadastro. Cadastro público habilitado retorna `approval_required` falso.
Durante a manutenção, somente `maintenance_mode` fica verdadeiro.
Configuração ausente ou desconhecida retorna HTTP 503 com `access_unavailable`.
A resposta descreve o comportamento do cliente e não concede acesso.
As regras de login da Etapa 02 permanecem válidas em todos os modos.

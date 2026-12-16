# Diretrizes permanentes para o Telix Mobile

Estas regras se aplicam a todas as tarefas neste repositório.

## 1. Escopo do trabalho

- Dedique o desenvolvimento exclusivamente ao Telix Mobile.
- Limite cada tarefa ao resultado solicitado pelo usuário.
- Concentre as implementações em `api/mobile` e `mobile_accounts`.
- Mantenha em `api/mobile` as rotas e os contratos da API mobile.
- Mantenha em `mobile_accounts` a lógica de contas e acesso mobile.
- Explique a necessidade de qualquer mudança fora dessas áreas antes de fazê-la.
- Se o pedido exigir mudanças na aplicação web, esclareça o escopo com o usuário.

## 2. Preservação do trabalho local

- Confira a branch atual e execute `git status --short` antes de editar.
- Identifique alterações preparadas, alterações pendentes e arquivos não rastreados.
- Preserve integralmente todas as alterações locais preexistentes.
- Leia o conteúdo atual dos arquivos relevantes antes de propor mudanças.
- Se houver edições sobrepostas, preserve o trabalho existente ao aplicar a mudança.
- Se não for possível conciliar as edições com segurança, peça orientação.
- Não descarte, oculte, sobrescreva ou remova trabalho local para limpar o repositório.
- Evite trocar de branch durante a tarefa.

## 3. Aplicação web em produção

- Preserve integralmente o comportamento da aplicação web em produção.
- Mantenha as rotas, telas, formulários e fluxos de navegação existentes.
- Preserve a autenticação web, a recuperação de acesso e o encerramento de sessão.
- Mantenha intactas as configurações de cookies, sessões e permissões da web.
- Não altere configurações globais de segurança para atender ao cliente mobile.
- Verifique se a inclusão de rotas mobile pode interferir nas rotas existentes.
- Se identificar risco de regressão na web, interrompa a mudança e informe o impacto.

## 4. APIs e regras clínicas

- Preserve os contratos de todas as APIs existentes.
- Mantenha métodos HTTP, parâmetros, campos, tipos e códigos de resposta.
- Preserve as validações, os formatos de erro e os critérios de acesso existentes.
- Isole adaptações de entrada e saída na camada da API mobile.
- Reutilize as regras clínicas existentes sem alterar seu comportamento.
- Não duplique cálculos ou critérios clínicos para atender a uma tela mobile.
- Preserve os controles de acesso aos dados clínicos em cada operação.
- Peça esclarecimento quando o requisito deixar uma regra clínica ambígua.

## 5. Autenticação, sessões e permissões mobile

- Isole a autenticação mobile da autenticação web.
- Restrinja os mecanismos de autenticação mobile às rotas correspondentes.
- Mantenha separados os ciclos de vida das sessões web e mobile.
- Não aceite uma sessão web como prova de autenticação mobile.
- Não permita que credenciais de sessão mobile concedam acesso à web.
- Garanta que a renovação ou revogação de uma sessão mobile preserve as sessões web.
- Defina explicitamente as permissões de cada operação mobile.
- Valide no servidor a identidade e a autorização de acesso ao recurso solicitado.
- Negue o acesso quando não for possível confirmar a permissão necessária.

## 6. Credenciais e dados pessoais

- Proteja senhas, chaves, tokens, cookies e demais segredos.
- Use os mecanismos de configuração segura já adotados pelo projeto.
- Não copie segredos para código, exemplos, testes, logs ou relatórios.
- Restrinja o tratamento de dados pessoais ao mínimo necessário para a tarefa.
- Retorne apenas os dados autorizados e necessários à funcionalidade mobile.
- Use dados fictícios em exemplos e cenários de teste.
- Remova identificadores pessoais e informações clínicas de mensagens de diagnóstico.
- Ao relatar uma exposição, descreva o problema sem reproduzir o conteúdo sensível.

## 7. Bancos de dados e migrations

- Exija autorização específica do usuário e confirmação do ambiente antes de qualquer acesso.
- Confirme qual banco, ambiente e operação estão abrangidos pela autorização.
- Aplique essas condições também a consultas de leitura e conexões de diagnóstico.
- Não presuma que a configuração local aponta para um banco de desenvolvimento.
- Verifique se testes, scripts ou comandos de gestão acessam um banco indiretamente.
- Não execute esses comandos se o acesso não estiver autorizado para o ambiente confirmado.
- Exija autorização específica e confirmação do ambiente para aplicar ou reverter migrations.
- A autorização para consultar dados não permite executar migrations.
- Se o destino ou o efeito do comando for incerto, aguarde esclarecimento.

## 8. Implementação e validação

- Priorize entregas funcionais, incrementais, testáveis e reversíveis.
- Defina o comportamento esperado e os critérios de aceitação antes de implementar.
- Faça a menor alteração que entregue a funcionalidade solicitada.
- Siga os padrões existentes e evite refatorações desnecessárias.
- Evite reformatação em massa, renomeações e atualizações de dependências sem relação com a tarefa.
- Planeje como reverter a entrega preservando as alterações locais anteriores.
- Respeite as restrições do usuário ao selecionar as verificações.
- Quando autorizado, valide o fluxo principal, as falhas esperadas e a negação de acesso.
- Confira se as mudanças permanecem no escopo e preservam a aplicação web.

## 9. Controle de versão e publicação

- Não execute commits, pushes ou deploys sem autorização explícita do usuário.
- Trate cada uma dessas ações como uma autorização independente.
- Antes de um commit autorizado, confira os arquivos e trechos preparados.
- Exclua do commit alterações alheias à tarefa sem descartar o trabalho local.
- Antes de um push autorizado, confira o remoto e a branch de destino.
- Antes de um deploy autorizado, confirme o ambiente e a versão a publicar.

## 10. Relatório final

Ao concluir cada tarefa, apresente um relatório objetivo.

- Resuma o resultado funcional e indique os arquivos criados ou alterados.
- Diferencie as mudanças da tarefa das alterações locais preexistentes.
- Informe as verificações executadas e os resultados observados.
- Indique quais validações ficaram pendentes e por quê.
- Registre decisões relevantes, limitações e riscos conhecidos.
- Quando aplicável, explique como validar ou reverter a entrega.
- Confira o estado final com `git status --short` e informe alterações inesperadas.

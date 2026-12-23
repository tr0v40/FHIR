# Pesquisas e artigos científicos

`GET /api/mobile/v1/conditions/<condicao_id>/treatments/<tratamento_id>/research/?ef=<beneficio_slug>`

Os dois parâmetros de caminho são IDs inteiros positivos do mesmo item da
Home, da Lista V4 ou dos Detalhes V2. O parâmetro de consulta `ef` é opcional.
Sem corpo, paginação ou seleção remota. Exige [sessão mobile](AUTENTICACAO.md)
no cabeçalho Authorization com esquema Token. Resposta JSON com
`Cache-Control: no-store`.

## Resposta fictícia completa (200)

```json
{
  "application": "Telix Mobile",
  "api_version": "v1",
  "status": "success",
  "data": {
    "condicao_id": 17,
    "condicao_slug": "alfa",
    "condicao_nome": "Alfa",
    "tratamento_id": 42,
    "tratamento_slug": "produto-x",
    "nome": "Produto X",
    "ef_slug": "reducao-persistente-dos-sintomas",
    "ef_aplicado": null,
    "tipos_eficacia": [
      {"id": 12, "slug": "prevencao", "nome": "Prevenção"},
      {"id": 13, "slug": "controle", "nome": "Controle"}
    ],
    "evidencias": [
      {
        "id": 31,
        "imagem": null,
        "resultados": [
          {
            "tipo": "Prevenção",
            "tipo_id": 12,
            "percentual": 87.5,
            "participantes_iniciaram_tratamento": 8,
            "participantes_com_beneficio": 7
          },
          {
            "tipo": "Controle",
            "tipo_id": 13,
            "percentual": 50.0,
            "participantes_iniciaram_tratamento": 10,
            "participantes_com_beneficio": 5
          }
        ],
        "rigor": 4,
        "participantes": 40,
        "publicacao": "02/2021",
        "paises": ["Brasil", "Chile"],
        "referencia": "Estudo fictício sobre o produto X",
        "link": "https://example.invalid/artigo",
        "resumo": "Descrição fictícia do estudo.",
        "autores": "Equipe Alfa"
      }
    ],
    "url_detalhes": "/api/mobile/v1/conditions/17/treatments/42/?ef=reducao-persistente-dos-sintomas"
  }
}
```

## Contrato e navegação

Todos os campos do exemplo estão presentes. ? indica que null é admitido.
O envelope contém application, api_version e status como strings e data
como objeto. Em data, os campos têm os seguintes significados.

| Campo | Tipo | Origem |
| --- | --- | --- |
| condicao_id, tratamento_id | inteiro | Chaves do par publicado em PaginaDetalheTratamento |
| condicao_slug, condicao_nome | string | CondicaoSaude.slug e nome |
| tratamento_slug, nome | string | DetalhesTratamentoResumo.slug e nome |
| ef_slug | string? | Contexto solicitado, último ef, sem espaços nas pontas e em minúsculas. Vazio vira null |
| ef_aplicado | null | Pesquisas não seleciona benefício efetivo nem aplica filtro |
| tipos_eficacia | lista de objetos | Tipos encontrados no par, uma vez por PK em ordem de primeira ocorrência. id inteiro, slug string? e nome string de TipoEficacia.tipo_eficacia |
| evidencias | lista de objetos | Todos os estudos do par na ordem da página |
| url_detalhes | string | Caminho relativo da API V2 gerado por reverse com os IDs. Contexto codificado com urlencode |

A rota web é `/pesquisas-e-artigos-sobre-tratamentos/<condicao_slug>/<tratamento_slug>`
sem barra no final, em core/public_urls.py, nome pesquisas_tratamento.
A view core/public_views_pesquisas.py (27–88, 158–255 e 286–287) usa ef só no
retorno à V2. O template core/templates/core/pesquisas_tratamento.html
(185–201) constrói o link de volta. A API aponta para a [V2 mobile](DETALHES_V2.md).

| ef recebido | ef_slug | Estudos e retorno |
| --- | --- | --- |
| Ausente, vazio ou espaços | null | Todos, retorno sem ef |
| Conhecido e com resultados | Normalizado | Todos, retorno com ef |
| Conhecido sem resultados | Normalizado | Todos, retorno com ef |
| Desconhecido | Normalizado | Todos, retorno com ef, inclusive se a V2 precisar escolher outro cartão |

A seleção padrão pertence à V2. Em pesquisas, ef_slug é contexto de origem
e pode diferir da seleção efetiva que a V2 fará ao voltar. Ao abrir pesquisas
a partir dos detalhes, usar ef_solicitado para repetir o comportamento web.
Na Home e na V4 usar ef_slug do item. Nunca resolver IDs por nomes ou URLs.
Os slugs de tipos cadastrados podem diferir dos slugs conceituais da V2.

## Estudos e indicadores

As linhas abaixo referem-se ao template de pesquisas e a core/models.py.

| Campo em evidencias[] | Tipo | Fonte e apresentação |
| --- | --- | --- |
| id | inteiro | PK de EvidenciasClinicas |
| imagem | string? | imagem_estudo.url, linhas 211–215. Mostrar imagem indisponível se ausente |
| resultados | lista de objetos | EficaciaPorEvidencia da evidência, linhas 221–237 |
| rigor | inteiro | rigor_da_pesquisa, linhas 242–254. Marcar níveis de 1 a 7 menores ou iguais ao valor |
| participantes | inteiro | numero_participantes do estudo, linha 260 |
| publicacao | string? | data_publicacao em MM/AAAA, linha 265 |
| paises | lista de strings | M2M paises e get_nome_display ou nome, linhas 270–290 |
| autores | string? | Texto bibliográfico público autores, linha 294, sem separar nomes por vírgula |
| referencia | string? | referencia_bibliografica, rotulado “Título do artigo” no model, linhas 297–301 |
| link | string? | link_estudo após validação, linhas 307–310 |
| resumo | string | descricao com truncatechars de 200 caracteres, linha 313. Quebras de linha em texto simples |

**Ordem e destaque.** A consulta considera a data completa decrescente,
datas ausentes por último e ID decrescente como desempate. O primeiro estudo
é o primeiro nessa ordem, sem destaque editorial. Cada resultado contém
tipo_id inteiro (FK), tipo string (nome cadastrado), percentual numérico,
participantes_iniciaram_tratamento e participantes_com_beneficio inteiros.
A fonte é EficaciaPorEvidencia (core/models.py 1096–1141). A propriedade
percentual_eficacia_calculado calcula beneficiados / iniciantes × 100 para
iniciantes positivos e 0,0 caso contrário. O total de participantes do estudo
não é esse denominador. Os dois contadores por resultado e o índice de tipos
são complementos estruturados para o aplicativo. Não usar os contadores
legados de EvidenciasClinicas, nem misturar resultados de placebo.

Percentuais em ordem decrescente, primeiro em destaque e demais secundários.
Empates preservam a entrada, sem desempate clínico adicional. Exibir com
duas casas decimais e %. Preservar todos os tipos, inclusive prevenção, cura e
categorias sem cartão V2. Sem resultados, manter o estudo com resultados
vazio. Um registro com percentual zero continua sendo um resultado.
Preservar textos vazios e null separadamente. Sem evidências, retornar 200
com evidencias e tipos_eficacia vazios e indicar “Sem evidências cadastradas”.

A expressão titulo_estudo do template (304) não corresponde a uma propriedade
do model nem é preenchida pela view. titulo é código interno. Não há título
adicional, critérios individuais de rigor, logotipo separado, gráficos,
tabelas, legendas, metodologia ou limitações estruturadas no conteúdo exibido.
Não inferir esses campos do resumo.

## Acesso, privacidade e erros

O par exige detalhe publicado e ambos os slugs endereçáveis. A consulta
restringe EvidenciasClinicas simultaneamente por tratamento e condição.
Não exige página V4 nem eficácia reconhecida. Não há indicador de publicação
por estudo ou autorização premium adicional nesta página. A sessão mobile
não concede permissões premium. Nenhuma avaliação, identidade de usuário,
comentário, informação de administração, caminho de arquivo, PDF ou dado de
placebo é incluído. Autores e referência são os textos publicados, cuja
qualidade depende do cadastro.

Links de estudo passam pelo PublicLinkField da V2 e pelo URLValidator do
Django, apenas HTTP(S) sem usuário. Ausência ou falha de validação produz
null. A API não acessa o destino. A validação de formato não atesta a
confiabilidade do artigo. Usar o navegador externo sem credenciais. Renderizar
texto via Text e imagens via URL de mídia, sem interpretar HTML nem enviar
tokens a destinos externos. Usar a sessão somente na origem da API mobile.

Exemplo de 404 sem detalhes internos.

```json
{"status":"error","code":"not_found","message":"Recurso não encontrado.","detail":"Recurso não encontrado."}
```

O tratador mobile cobre 401 invalid_session, 403 access_denied, 404 not_found,
405 method_not_allowed, 406 not_acceptable, 503 maintenance ou access_unavailable
e 500 internal_error. Caminhos que não casam com os conversores inteiros ficam
fora da view. Mantêm-se grupo, aprovação, validade, confirmação de e-mail,
revogação e manutenção.

## React Native, desempenho e homologação

- A V2 mobile mostra cinco estudos inicialmente, resumo de até 400 caracteres
  e omite autores. Pesquisas entrega todos de uma vez, com autores e até 200
  caracteres. Não existe expansão do resumo ou paginação na página completa.
- O CSS embutido empilha os cartões até 768 px. Mostrar três países e a
  quantidade excedente. Permitir toque para ver todos, equivalente ao tooltip
  por hover no desktop. O JavaScript de analytics e de seleção do rodapé
  (core/google_analytics.html e core/includes/footer_telix.html) não interfere
  nas pesquisas. Não incluir navegação institucional ou rastreadores.
- O serviço reaproveita _pagina_publicada e _estudos da V2. A página usa
  select_related e carrega apenas a identificação. Países e resultados são
  carregados em lote, com select_related para tipos. A consulta direta de
  evidências não multiplica linhas. Evita as consultas por evidência do loop
  web. O teste espera quatro consultas com um e doze estudos e nenhuma na
  serialização. Contagem confirmada pelos testes automatizados da suíte research. O volume em memória cresce com o conjunto
  completo. Usar FlatList com id, sem reordenar nem recalcular os indicadores.
- Após autorização do ambiente local, executar [research e all](../../mobile_accounts/local_tests/README.md).
  Comparar na web e no app o mesmo par via Home, V4 e V2. Verificar ef ausente,
  inválido e sem resultados, datas iguais e ausentes, resultados múltiplos,
  países, autoria, resumo, imagens, links, lista vazia, retorno à V2 e negativas
  de acesso. Não registrar tokens ou dados pessoais na homologação.

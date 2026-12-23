# Lista V4 de tratamentos por condição

`GET /api/mobile/v1/conditions/<condicao_id>/treatments/`

O parâmetro de caminho é o ID inteiro positivo de `condicoes_home[].id`.
Sem corpo, filtros ou paginação de servidor. Use a sessão mobile no cabeçalho
`Authorization` com esquema `Token`. A [política mobile](AUTENTICACAO.md) exige
usuário ativo, sessão válida, perfil aprovado, e-mail confirmado e grupo de acesso.
A resposta usa JSON e `Cache-Control: no-store`.

## Exemplo fictício de sucesso (200)

```json
{
  "application": "Telix Mobile",
  "api_version": "v1",
  "status": "success",
  "data": {
    "condicao": {"id": 17, "slug": "alfa", "nome": "Alfa"},
    "titulo": "Tratamentos para alfa",
    "introducao": "Classificados por tipo de benefício obtido pelos pacientes com o uso dos tratamentos, com base em pesquisas científicas, e ordenados por eficácia.",
    "grupos": [
      {
        "slug": "crise",
        "nome": "Crise",
        "total": 1,
        "acoes": [
          {"parametro": "filtro", "valor": "seguranca", "url": "/tratamentos/alfa/com-filtros/?grupo=crise&filtro=seguranca"},
          {"parametro": "filtro", "valor": "contraindicacao", "url": "/tratamentos/alfa/com-filtros/?grupo=crise&filtro=contraindicacao"}
        ],
        "tratamentos": [
          {
            "tratamento_id": 42,
            "tratamento_slug": "produto-x",
            "condicao_id": 17,
            "condicao_slug": "alfa",
            "nome": "Produto X",
            "fabricante": "Exemplo",
            "tipos": ["Tipo A"],
            "imagem": null,
            "principio_ativo": "",
            "descricao": "Descrição fictícia",
            "bom": {
              "beneficio_slug": "reducao-temporaria-dos-sintomas",
              "min": 20.0,
              "max": 80.0,
              "min_str": "20,00",
              "max_str": "80,00"
            },
            "otimo": null,
            "participantes": 20,
            "rigor": 4,
            "contraindicacoes": 2,
            "reacoes_adversas": 3,
            "risco_percentual": "8.50",
            "custo_brl": "12.30",
            "prazo": {"min": 1, "max": 3, "unidade": "dia", "texto": "1 dia a 3 dias"},
            "posicao": 1,
            "visivel_inicial": true,
            "ef_slug": "reducao-temporaria-dos-sintomas",
            "url": "/tratamentos-v2/alfa/produto-x/?ef=reducao-temporaria-dos-sintomas"
          }
        ]
      }
    ],
    "total": 1,
    "limite_inicial": 50,
    "url_filtros": "/tratamentos/alfa/com-filtros/"
  }
}
```

## Tipos e origem

Todos os campos são obrigatórios na resposta. `?` indica valor anulável.
O envelope da Home preserva três strings e o objeto `data`.

| Campo em data | Tipo | Origem e consumo |
| --- | --- | --- |
| condicao | objeto | CondicaoSaude com id inteiro, slug e nome strings |
| titulo, introducao | string | Cabeçalho do template lista_tratamentos_v4.html, linhas 4083–4098 |
| grupos | array de objetos | Ordem de montar_listas_v4. O slug identifica o grupo, sem ID de banco ou descrição própria |
| total, limite_inicial | inteiro | preparar_paginacao_v4 e LIMITE_INICIAL_V4. Total de cartões, incluindo repetições entre grupos |
| url_filtros | string | Caminho relativo da rota tratamentos_dinamicos_unificados |
| grupos[].slug, nome | string | Identificador e título definidos no mapa V4 |
| grupos[].total | inteiro | Quantidade de cartões no grupo |
| grupos[].acoes | array de objetos | parametro, valor e url são strings. Atalhos do template, linhas 4257–4467 |
| grupos[].tratamentos | array de objetos | Cartões na ordem do site |

| Campo do cartão | Tipo | Origem |
| --- | --- | --- |
| tratamento_id, condicao_id | inteiro | PK de DetalhesTratamentoResumo e CondicaoSaude |
| tratamento_slug, condicao_slug | string?, string | Slugs persistidos. Um tratamento pode ter slug vazio |
| nome, fabricante, principio_ativo | string | Tratamento. Fabricante é metadado adicional como na Home. Exibir ND para princípio ativo vazio |
| tipos | array de strings | Nomes em tipo_tratamento.all(), vazio se ausentes |
| imagem | string? | URL do arquivo cadastrado. Usar imagem padrão se ausente |
| descricao | string | descricao_lista da relação visível, depois descrição geral, depois string vazia |
| bom, otimo | objeto? | beneficio_slug string, min e max números percentuais, min_str e max_str strings com duas casas e vírgula |
| participantes, rigor | inteiro? | participantes_v4 e rigor_v4. Rigor entre 1 e 7 |
| contraindicacoes, reacoes_adversas | inteiro | Contagens das relações contraindicacoes e reacoes_adversas_detalhes |
| risco_percentual, custo_brl | string decimal? | risco_v4 e custo_medicamento, duas casas e ponto, sem símbolos |
| prazo | objeto? | min e max inteiros anuláveis, unidade e texto strings. Propriedades de formatação do tratamento |
| posicao, visivel_inicial | inteiro, booleano | Posição global a partir de 1 e visibilidade inicial |
| ef_slug, url | string, string? | Benefício do detalhe e caminho web com ef. URL nula se o slug do tratamento não atender ao conversor da rota |

## Regras do site reaproveitadas

1. Em `fhir_system/urls.py`, tanto `/<condicao_slug>/` (pagina_lista_v2)
   quanto `/listas-v4/<condicao_slug>/` chamam pagina_lista_v4.
   A API procura por ID a primeira PaginaListaTratamento publicada com
   TEMPLATE_ORIGEM (`core/lista_tratamentos_v2.html`) e exige slug de condição
   compatível com a rota. Ausência de página válida gera 404.
2. Em `core/public_views_listas2.py`, montar_segmentos_lista_v2 usa
   get_tipos_pagina_v2 (M2M ou tipo legado), classificar_tipo_eficacia_v2 e
   montar_items_lista_v2. Exige EficaciaPorEvidencia do tipo configurado com
   evidência da condição exata, detalhe publicado do par, ausência entre os
   ocultos e primeira TratamentoCondicao visível por filtro_relacao_condicao.
   Esse último filtro legado admite PK, slug, nome ou condition não vazio.
   Homônimos podem afetar a escolha da relação e descrição. A consulta de
   evidências e a de publicação continuam restritas ao ID solicitado.
3. O model EficaciaPorEvidencia.percentual_eficacia_calculado usa a razão
   entre beneficiados e iniciantes em porcentagem e devolve 0 se o denominador
   não for positivo. O helper obtém extremos por benefício. Ausência do
   benefício inteiro é null. Não recalcular ou limitar valores pelo CSS.
4. Em `core/public_views_listas4.py`, MAPA_BENEFICIOS_V4 e montar_listas_v4
   juntam os benefícios por PK dentro de cada grupo. Crise precede Melhora
   duradoura. Bom corresponde a redução e Ótimo a eliminação, temporárias
   em Crise e persistentes em Melhora duradoura. Controle e remissão seguem
   a classificação V2. Cura e prevenção não geram cartões. Sem exceção
   específica por doença. Ordenação decrescente pelo máximo de Bom, depois
   de Ótimo (ausente usa -1 apenas na chave). Empates preservam a ordem
   de entrada, sem garantia adicional do banco. Grupos vazios são omitidos.
   Página válida sem cartões retorna 200 com grupos vazio e total 0.
5. complementar_indicadores_v4 agrega todas as evidências do par, inclusive
   de outros benefícios. Soma participantes não negativos e usa o maior rigor
   válido. O risco é o maior reacao_max do tratamento, independente da condição.
   O template (linhas 4163–4205) usa custo e prazo do tratamento geral, mesmo
   se a relação tiver prazo próprio. Limites iguais aparecem uma vez.
6. O serviço mantém os helpers clínicos sem executar views. Os tipos vêm do
   prefetch original. Uma agregação com contagens distintas substitui os dois
   count por cartão. O helper V2 ainda consulta relações e eficácias por
   tratamento e segmento. Evitar duplicar essa lógica requer manter esse custo
   nesta etapa. O teste compara o custo adicional para um e quatro tratamentos
   e exige serialização sem SQL. Não há medição de latência ou cache persistente.

## React Native e navegação

Preservar a ordem dos arrays e usar grupo, condicao_id e tratamento_id como
chave composta. Mostrar todos os cartões em lotes globais de limite_inicial,
inclusive ao saltar para outro grupo. A resposta já contém todos os lotes,
como no JavaScript da página. Banners, menu institucional e rodapé geral
ficam fora do catálogo. Usar traço para métricas ausentes e nível de rigor
nulo sem marcação. A web também usa traço para participantes iguais a zero.
Exibir as faixas com min_str, “a”, max_str e %. Usar prazo.texto.

Detalhes prioriza o slug de Bom e usa Ótimo na ausência de Bom. O cartão V4
não oferece link direto para artigos. Os IDs do par estão disponíveis para
navegação posterior. Para filtros usar o slug do grupo e os parâmetros das
ações. Crise oferece segurança e contraindicação. Melhora duradoura oferece
ordenação por custo, prazo e risco e filtro de segurança. Resolver caminhos
legados contra a origem web apropriada, inclusive a origem React para filtros.
Nunca encaminhar a sessão mobile a esses destinos. Detalhes, artigos e filtros
não são endpoints mobile desta entrega.

## Erros

Exemplo para condição indisponível, sem revelar o motivo da indisponibilidade.

```json
{"status":"error","code":"not_found","message":"Recurso não encontrado.","detail":"Recurso não encontrado."}
```

O tratador de api/mobile/errors.py mantém strings status, code, message e detail.
401 invalid_session (inclui sessão revogada), 403 access_denied, 404 not_found,
405 method_not_allowed, 406 not_acceptable, 503 maintenance ou access_unavailable
e 500 internal_error. Caminhos que não casam com o conversor de inteiro ficam
fora da view. A suíte local é `v4` e também integra `all`.

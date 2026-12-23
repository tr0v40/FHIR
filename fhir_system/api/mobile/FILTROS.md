# Lista unificada de tratamentos com filtros · 08C.4

`GET /api/mobile/v1/conditions/<int:condicao_id>/treatments/filtered/`

Use o ID da condição da Home ou V4. A rota literal fica ao lado da lista e do detalhe por inteiro. Uma consulta devolve catálogo de opções e todos os resultados da seleção. Não há endpoint adicional, busca por nome, paginação de servidor ou preferência persistida.

## Mapa do site

Os caminhos abaixo partem de `fhir_system`. As rotas de `fhir_system/urls.py` entregam a aplicação React por `core.views.react_app` ou `TemplateView` com `index.html`. O roteador é `frontend/src/App.js`. Os componentes estão em `frontend/src/templates`.

| Entrada web | Componente e fontes |
| --- | --- |
| `/tratamentos-crise-enxaqueca-com-filtros/` e `/tratamentos-controle-enxaqueca-com-filtros/` | `Tratamentos_crises_filtros/Tratamentos.js` e `Tratamentos_controle_filtros/Tratamentos.js`. React aceita sufixos e também mapeia sua raiz para crise. Django tem curinga para controle com filtros e, em crise, para o caminho sem o sufixo com filtros. As rotas sem filtros têm views próprias. |
| `/tratamentos/<condicao_slug>/<tipo_eficacia_slug>/com-filtros/` | `tratamentos_dinamicos_com_filtros`, componente `tratamentosDinamicos/TratamentosDinamicos.js`. Não existe o prefixo sugerido `/tratamentos-dinamicos/`. A versão inglesa `/treatments/<conditionSlug>/filter/<efficacySlug>/with-filters/` é outra tela. |
| `/tratamentos/<condicao_slug>/com-filtros/` | `tratamentos_dinamicos_unificados`, componente `tratamentosDinamicos/TratamentosUnificados.js`. É o destino da V4. Não há alias unificado por tipo ou doença. |

As duas telas antigas de enxaqueca chamam `/api/detalhes-tratamentos/?tela=crise` ou `?tela=controle` com tipos fixos `reducao-de-sintomas` e `controle` na consulta de eficácia. A dinâmica por tipo usa `/api/detalhes-tratamentos-dinamicos/`. As três usam `/api/eficacia-por-evidencia-dinamica/` com `condicao_slug` e `tipo_eficacia_slug`, e `/api/tratamento-reacoes-adversas/max-por-tratamento/?ids=...`. Em `api/urls.py`, `api/views.py` e `api/services/tratamentos_dinamicos.py`, os viewsets montam querysets e `get_ids_validos_lista_pt` limita por página publicada do tipo, evidência, detalhe e relação. React aplica público, contraindicações e ordenação, com eficácia inicial e blocos de 24. Esse fluxo não alimenta a unificada.

### Caminho efetivo

1. `/<condicao_slug>/` e `/listas-v4/<condicao_slug>/` usam `core.public_views_listas4.pagina_lista_v4`. Em `core/templates/core/lista_tratamentos_v4.html`, os atalhos enviam `grupo=crise` com `filtro=seguranca|contraindicacao` ou `grupo=melhora-duradoura` com `ordenar=custo|prazo|risco` ou `filtro=seguranca`. A unificada lê apenas o slug do caminho. Abra a API sem copiar a query da V4. Enviar explicitamente `ordenar` à API já aplica a ordenação.
2. Axios consulta `/api/lista-tratamentos-unificada/?condicao_slug=...`. Em `api/views.py`, `ListaTratamentosUnificadaAPIView.get` chama `montar_segmentos_lista_v2` e `obter_indicadores_lista_v4`. O serializer web é `api/serializers.py::DetalhesTratamentoResumoTelaControleSerializer`. A consulta auxiliar de risco em lotes de 100 atende ao processamento antigo de grupos. Os cartões renderizados usam os indicadores do primeiro retorno.
3. `consolidarTratamentosV4.js` forma um Map por ID. `FiltrosDinamicos.js` edita a seleção. `TratamentosUnificados.js` aplica filtros e ordem sobre os cartões consolidados. A API mobile executa essas operações no servidor. As alternativas internas rigor, participantes, contagens de contraindicações e reações não são opções do seletor.
4. `TratamentoCardV4.js` mostra Melhora duradoura e Crises, Ótimo antes de Bom em cada quadro. Acesso a `/tratamentos-v2/<condicao_slug>/<tratamento_slug>/?ef=...` pelo cartão. `FooterUnificado.js`, banners, ícones, aviso “Não se automedique”, painel responsivo e degradê são apresentação. `TratamentosDinamicos.css`, `TratamentosUnificados.css` e `TratamentosUnificadosV4.css` não modificam o conjunto clínico. Desktop e celular compartilham a seleção.

## Consulta e matriz de combinação

| Parâmetro e controle | Tipo e padrão | Efeito |
| --- | --- | --- |
| `publico` · Filtre por grupo | Uma string, `todos` | Todos ou uma chave de `opcoes.publico`. Exige valor afirmativo em `DetalhesTratamentoResumo.indicado_<chave>` para o público específico. Aceita sim, s, true, 1 ou yes após normalização. Vazio, ausente ou 0 no registro não satisfaz o público específico. |
| `contraindicacao` · Contraindicações | Inteiro positivo repetível, lista vazia | Valores de `opcoes.contraindicacoes[].id`. Exclui o cartão se qualquer nome selecionado coincidir com uma contraindicação vinculada. Sem seleção todos passam por este critério. |
| `ordenar` · Ordenar por característica | Uma string, `nenhuma` | Uma chave de `opcoes.ordenar`. Atua após a seleção. |
| `ordem` · Direção | Uma string, `desc` | `asc` ou `desc`. Ignorada para nenhuma. |

Os dicionários do exemplo contêm todas as chaves e rótulos fixos. As contraindicações vêm da relação M2M com `Contraindicacao` de todos os itens elegíveis antes dos filtros, inclusive o segmento de cura. A web deduplica por nome exato. A API usa o menor ID disponível para o mesmo nome e ordena pelo texto normalizado. Para comparação, remove acentos combinantes U+0300 a U+036F após NFD, converte em minúsculas e apara espaços externos. Nomes diferentes podem coincidir após normalização. A ordem alfabética pode diferir de `localeCompare('pt-BR')` em acentos e pontuação.

| Público | Nenhuma restrição | Uma A | Várias A e B |
| --- | --- | --- | --- |
| Todos | Todos os cartões | Sem A | Sem A e sem B |
| Específico P | Indicado para P | P E NÃO A | P E NÃO (A OU B) |

A ausência de vínculo não comprova segurança. Não há combinação de vários públicos, escolha de reação adversa, frequência, faixa de preço, limite de risco, prazo, rigor, participantes, princípio ativo, tipo de tratamento ou benefício. Preço e eficácia, assim como risco e prazo, são alternativas de ordenação mutuamente exclusivas.

Exemplo de seleção múltipla com IDs fictícios disponíveis na condição solicitada

`?publico=idosos&contraindicacao=37&contraindicacao=52&ordenar=risco&ordem=asc`

Espaços externos e valores vazios são ignorados. Repetições iguais contam uma vez, inclusive zeros à esquerda em IDs. Envie um ID por parâmetro, de 1 a 9223372036854775807, até 19 dígitos ASCII. Valores escalares conflitantes, nomes desconhecidos, opções inválidas, listas com vírgula ou IDs fora das opções retornam 400. A validação sintática vem antes da montagem. A associação de cada opção é verificada contra o catálogo autorizado da condição.

## Publicação, consolidação e ordem

- `PaginaListaTratamento` publicada, única para a condição e template `core/lista_tratamentos_v2.html`, com slug endereçável. Em `core/public_views_listas2.py`, `get_tipos_pagina_v2` considera os tipos configurados, recorrendo ao tipo antigo quando a coleção está vazia. `classificar_tipo_eficacia_v2` e `get_grupos_fixos_eficacia_v2` definem os segmentos.
- A adaptação em lote de `montar_items_lista_v2` exige `EficaciaPorEvidencia` de tipo configurado ligada a `EvidenciasClinicas` do par, detalhe `PaginaDetalheTratamento` publicado, vínculo `TratamentoCondicao.aparecer_na_lista` e exclusão de `tratamentos_ocultos`. Para isolar condições homônimas, o vínculo e a descrição exigem os IDs exatos. A web também aceita nomes e campos traduzidos. A API não busca textos em outros pares.
- Ordem de entrada conforme `MAPA_BENEFICIOS_V4` e segmentos originais. Redução dos sintomas → crise/bom, eliminação → crise/otimo, controle → melhora_duradoura/bom, remissão → melhora_duradoura/otimo. Prevenção e tipos desconhecidos não formam segmentos. Cura não forma cartão. Cada segmento entra por máximo decrescente, preservando a sequência de IDs distintos nos empates. O SQL original não fixa desempate. Um ID mantém sua primeira posição e acumula todas as faixas. Mesmo nome com IDs diferentes permanece separado.
- `_montar_eficacias_cards` de `core/public_views_detalhes2.py` reúne extremos dos percentuais do model. Beneficiados divididos pelos iniciantes vezes 100 quando iniciantes positivos, senão zero conforme `percentual_eficacia_calculado`. Sem resultado, faixa nula.
- Ordenação explícita estável com nulos no fim nas duas direções e zero numérico válido. Eficácia usa o maior máximo das quatro faixas. Preço usa `custo_medicamento`. Risco usa o maior `reacao_max`. Prazo reproduz `durationMinutes` com média dos limites em minutos ou único limite disponível. Segundo vale 1/60, minuto 1, hora 60, dia 1440, semana e sessão 10080, unidade desconhecida 1. A consulta unificada não anota `prazo_medio_minutos`. Não extrapolar a equivalência sessão/semana para usos clínicos.
- Para `ef_slug`, a primeira faixa disponível na ordem de entrada define o segmento. `get_tipo_filtro_react_v2` prioriza tipos da V1 publicada e usa o slug real ou, na falta dele, o conceitual do segmento. A V2 pode escolher seu benefício padrão quando o slug real não for conceitual. Pesquisas mantém o contexto sem filtrar estudos por ele.

## Resposta fictícia completa

`GET /api/mobile/v1/conditions/21/treatments/filtered/?publico=adultos&ordenar=custo&ordem=asc`

~~~json
{
  "application": "Telix Mobile",
  "api_version": "v1",
  "status": "success",
  "data": {
    "condicao": {
      "id": 21,
      "slug": "alfa",
      "nome": "Alfa"
    },
    "opcoes": {
      "publico": {
        "todos": "Todos",
        "criancas": "Crianças",
        "adolescentes": "Adolescentes",
        "adultos": "Adultos",
        "idosos": "Idosos",
        "lactantes": "Lactantes",
        "gravidez": "Gravidez"
      },
      "ordenar": {
        "nenhuma": "Nenhuma",
        "eficacia": "Eficácia",
        "risco": "Risco",
        "prazo": "Prazo para efeito",
        "custo": "Preço"
      },
      "ordem": {
        "desc": "Maior para menor",
        "asc": "Menor para maior"
      },
      "contraindicacoes": [
        {
          "id": 37,
          "nome": "Exemplo"
        }
      ]
    },
    "aplicados": {
      "publico": "adultos",
      "ordenar": "custo",
      "ordem": "asc",
      "contraindicacao": []
    },
    "total": 1,
    "total_filtrado": 1,
    "limite_inicial": 50,
    "tratamentos": [
      {
        "tratamento_id": 42,
        "tratamento_slug": "produto-x",
        "condicao_id": 21,
        "condicao_slug": "alfa",
        "nome": "Produto X",
        "fabricante": "Laboratório X",
        "tipos": [
          "Tipo X"
        ],
        "imagem": null,
        "principio_ativo": "Substância X",
        "descricao": "Exemplo fictício.",
        "participantes": 20,
        "rigor": 3,
        "contraindicacoes": 1,
        "reacoes_adversas": 0,
        "risco_percentual": null,
        "custo_brl": "12.50",
        "prazo": {
          "min": 1,
          "max": 2,
          "unidade": "dia",
          "texto": "1 dia a 2 dias"
        },
        "posicao": 1,
        "visivel_inicial": true,
        "ef_slug": "controle",
        "eficacias": {
          "melhora_duradoura": {
            "bom": {
              "beneficio_slug": "reducao-persistente-dos-sintomas",
              "min": 60,
              "max": 60,
              "min_str": "60,00",
              "max_str": "60,00"
            },
            "otimo": null
          },
          "crise": {
            "bom": null,
            "otimo": null
          }
        },
        "url_detalhes": "/api/mobile/v1/conditions/21/treatments/42/?ef=controle",
        "url_pesquisas": "/api/mobile/v1/conditions/21/treatments/42/research/?ef=controle"
      }
    ]
  }
}
~~~

## Campos e consumo nativo

| Campo | Tipo e origem |
| --- | --- |
| `application`, `api_version`, `status` | Strings do envelope mobile. `data` é objeto. |
| `condicao` | Objeto de `CondicaoSaude` com id inteiro, slug e nome textuais. |
| `opcoes`, `aplicados` | Objeto de mapas string → rótulo e lista de opções com id inteiro e nome textual. Seleção efetiva contém três strings e lista de inteiros. |
| `total`, `total_filtrado`, `limite_inicial` | Inteiros de cartões únicos antes e depois dos filtros e tamanho do bloco visual. `tratamentos` é a lista completa após a seleção. |
| IDs e slugs do cartão | IDs inteiros do par. Slugs textuais, tratamento pode vir vazio ou nulo. |
| `nome`, `fabricante`, `principio_ativo`, `tipos`, `imagem` | Textos do resumo, lista de nomes de TipoTratamento e URL de mídia ou null. Fabricante é preservado como na API V4, mesmo sem linha própria no cartão web. |
| `descricao` | Texto da relação visível, depois descrição geral ou string vazia. |
| `eficacias` | Dois objetos com `bom` e `otimo`. Cada faixa é null ou objeto com slug conceitual, extremos numéricos percentuais e strings com duas casas e vírgula. |
| `participantes`, `rigor` | Inteiros ou null. `obter_indicadores_lista_v4` soma participantes não negativos e toma o maior rigor entre 1 e 7 em todas as evidências do par, inclusive de outros tipos. |
| `contraindicacoes`, `reacoes_adversas`, `risco_percentual` | Contagem inteira de vínculos distintos de contraindicação e de registros DetalhesTratamentoReacaoAdversa do tratamento. Risco máximo decimal em string com duas casas ou null. Nenhuma reação cadastrada não significa risco zero. |
| `custo_brl`, `prazo` | String decimal com duas casas ou null. Prazo do resumo ou null com limites inteiros anuláveis, unidade e texto via `api/mobile/treatments._prazo`. Limite ausente é omitido do texto, evitando “None dias”. |
| `posicao`, `visivel_inicial` | Inteiro desde 1 e booleano recalculados após ordenar. |
| `ef_slug`, `url_detalhes`, `url_pesquisas` | String do contexto e caminhos relativos mobile obtidos por reverse. Ambos nulos se o slug de tratamento for inválido. Pesquisas é um atalho adicional disponível no app. |

Renderize texto simples, BRL e percentuais em pt-BR. Mostre “—” para informação indisponível. No rigor, preencha os níveis de 1 até o valor informado. Ao aplicar ou limpar, reinicie a exibição em 50 e expanda de 50 em 50 sem nova consulta. Use o ID do tratamento como chave e mantenha a ordem da resposta. `total=0` indica lista sem cartões. Se apenas `total_filtrado=0`, ofereça limpar filtros. Ambos retornam 200 com `tratamentos=[]`.

## Segurança, custo e homologação

`MobileAPIView` mantém Token mobile, sessão válida, grupo, aprovação, confirmação de e-mail, manutenção, JSON e `Cache-Control: no-store`. Sem permissões premium adicionais. Use autenticação apenas na origem da API. Não envie o token a imagens externas. O tratador mobile devolve status error, code, message, detail e errors para validação. Principais falhas são 400 invalid_request, 401 invalid_session, 403 access_denied, 404 not_found (inclusive configuração duplicada ou inexistente), 405 method_not_allowed e 503 maintenance ou access_unavailable. A negociação de conteúdo do DRF continua válida.

O serviço usa select_related, Exists, subconsulta de ocultos, prefetch de relações, contraindicações e tipos, leitura em lote das eficácias e três agregações dos indicadores para os selecionados. IDs distintos por segmento preservam a entrada dos empates. A seleção por nomes normalizados e os máximos consolidados dependem do catálogo completo. O custo de memória cresce com tratamentos, vínculos e resultados de eficácia. Ordenar N cartões custa O(N log N), além da ordenação por segmento e das opções. Não há cache persistente. Na fixture com um segmento, a suíte exige 12 consultas de serviço para 1 e 51 cartões filtrados e zero na serialização. Segmentos adicionais podem exigir outra consulta de IDs e outra de destino. São contagens confirmadas pelos testes automatizados no [executor isolado](../../mobile_accounts/local_tests/README.md).

1. Após revisar, execute `filters` e `all` no executor e confira a remoção dos bancos temporários.
2. Em ambiente local autorizado, escolha pela Home uma condição com mais de um segmento. Compare V4 → unificada web com a rota mobile sem parâmetros. Registre ordem por ID, faixas e totais antes da expansão.
3. Compare cada público e duas contraindicações isoladas e juntas. Verifique limpar, seleção sem resultados e opções inalteradas. Alterne os quatro critérios nas duas direções com ausentes, zeros e empates.
4. Compare indicadores e prazo parcial, expanda além do 50º e abra detalhes e pesquisas conferindo IDs, ef solicitado e benefício efetivo. Verifique resposta anônima e no-store. Não registre tokens nem dados pessoais.
5. Para reversão antes de commit, retire apenas a rota e view novas com seus imports, os arquivos da funcionalidade e o registro e documentação da suíte, preservando edições posteriores.

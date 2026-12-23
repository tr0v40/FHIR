# Detalhes do tratamento V2

`GET /api/mobile/v1/conditions/<condicao_id>/treatments/<tratamento_id>/?ef=<beneficio_slug>`

Use os dois IDs inteiros positivos do mesmo item da Home ou da lista V4.
Envie opcionalmente o slug conceitual do benefício em `ef`. Sem corpo.
A resposta usa o envelope da Home e `Cache-Control: no-store`.
A [sessão mobile](AUTENTICACAO.md) é obrigatória no cabeçalho Authorization
com esquema Token. Aplicam-se validade, revogação, grupo, aprovação, e-mail
confirmado, usuário ativo e manutenção.

## Exemplo fictício completo (200)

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
    "fabricante": "Exemplo",
    "principio_ativo": "Componente",
    "tipos": ["Tipo A"],
    "descricao": "Descrição fictícia",
    "imagem": null,
    "ef_solicitado": "reducao-persistente-dos-sintomas",
    "ef_slug": "reducao-persistente-dos-sintomas",
    "eficacia": {
      "explicacao": "De acordo com as pesquisas, as taxas mínimas e máximas de pacientes que apresentaram benefícios após iniciar o tratamento foram:",
      "beneficios": [
        {"slug":"reducao-temporaria-dos-sintomas","nome":"Redução temporária dos sintomas","ordem":1,"tem_dados":false,"min":null,"max":null,"min_str":null,"max_str":null},
        {"slug":"eliminacao-temporaria-dos-sintomas","nome":"Eliminação temporária dos sintomas","ordem":2,"tem_dados":false,"min":null,"max":null,"min_str":null,"max_str":null},
        {"slug":"reducao-persistente-dos-sintomas","nome":"Redução persistente dos sintomas","ordem":3,"tem_dados":true,"min":60.0,"max":60.0,"min_str":"60,00","max_str":"60,00"},
        {"slug":"eliminacao-persistente-dos-sintomas","nome":"Eliminação persistente dos sintomas","ordem":4,"tem_dados":false,"min":null,"max":null,"min_str":null,"max_str":null},
        {"slug":"cura","nome":"Cura","ordem":5,"tem_dados":false,"min":null,"max":null,"min_str":null,"max_str":null}
      ]
    },
    "pesquisas": {
      "url": "/pesquisas-e-artigos-sobre-tratamentos/alfa/produto-x?ef=reducao-persistente-dos-sintomas",
      "limite_inicial": 5,
      "evidencias": [
        {
          "id": 31,
          "imagem": null,
          "resultados": [{"tipo":"Controle","percentual":60.0}],
          "rigor": 4,
          "participantes": 30,
          "publicacao": "02/2021",
          "paises": ["Brasil"],
          "referencia": "Referência fictícia",
          "link": "https://example.invalid/estudo",
          "resumo": "Resumo fictício"
        }
      ]
    },
    "prazo": {"min":1,"max":3,"unidade":"dia","texto":"1 dia a 3 dias"},
    "quando_usar": "Texto fictício",
    "seguranca": [
      {"grupo":"criancas","nome":"Crianças menores de 12 anos","indicado":"NÃO","motivo":null},
      {"grupo":"adolescentes","nome":"Adolescentes 12 a 17 anos","indicado":"NÃO","motivo":null},
      {"grupo":"idosos","nome":"Idosos +65 anos","indicado":"NÃO","motivo":null},
      {"grupo":"adultos","nome":"Adultos","indicado":"SIM","motivo":null},
      {"grupo":"lactantes","nome":"Lactantes","indicado":"SIM","motivo":null},
      {"grupo":"gravidez","nome":"Gravidez","indicado":"SIM","motivo":null}
    ],
    "contraindicacoes": [{"nome":"A","descricao":"Exemplo","imagem":null}],
    "custo": {"valor_brl":"12.30","especificacao":"","compra":null},
    "links": {"opiniao_especialista":null,"genericos_similares":null},
    "alertas": null,
    "reacoes_adversas": [
      {"reacao":{"nome":"B","descricao":"Exemplo","imagem":null},"min":2.0,"max":7.0,"frequencia":"Comum","faixa":"2,00% a 7,00%"}
    ],
    "avaliacoes": {"total":0,"media":0.0,"estrelas_preenchidas":0}
  }
}
```

## Seleção, publicação e limites de acesso

Origem em `fhir_system/urls.py` 241–243 e `core/public_views_detalhes2.py`
162–266. A página web usa `/tratamentos-v2/<condicao_slug>/<tratamento_slug>/`.
O vínculo autorizador é PaginaDetalheTratamento publicada para os dois IDs.
Ambos os slugs precisam caber na rota pública. A página independe da publicação
da lista, da seleção V4 e da existência de evidências. A primeira relação
TratamentoCondicao com aparecer_na_lista habilitado e que atende
filtro_relacao_condicao fornece a descrição. O helper legado admite PK, slug,
nome ou condition não vazio. Homônimos podem influenciar essa descrição.
Publicação e estudos são sempre verificados pelo par exato de IDs.

A view normaliza o último ef recebido com strip e lower. As linhas 419–441
selecionam o cartão principal por compatibilidade. A exibição mantém os cinco
cartões e todos os estudos, independentemente do parâmetro.

| Entrada ef | ef_solicitado | ef_slug efetivo | URL de pesquisas |
| --- | --- | --- | --- |
| Ausente ou só espaços | null | Primeiro com dados ou null | Sem ef |
| Slug conhecido com dados | Normalizado | Mesmo slug | ef normalizado |
| Slug conhecido sem dados | Normalizado | Mesmo slug | ef normalizado |
| Desconhecido | Normalizado | Primeiro com dados ou null | ef normalizado, codificado como um valor |

Apenas o slug efetivo identifica uma categoria válida. Usar tem_dados para
saber quais têm resultados. A URL remete à rota web pesquisas_tratamento
de `core/public_urls.py`. A tela de artigos mobile ainda não existe.

## Campos e regras de apresentação

Todos os campos do exemplo são enviados. O sinal ? indica que null é aceito.
O envelope contém três strings e o objeto data. As linhas do template abaixo
referem-se a `core/templates/core/detalhes_tratamentos_v2.html`.

| Campo de data | Tipo JSON | Origem |
| --- | --- | --- |
| condicao_id, tratamento_id | inteiro | PK de CondicaoSaude e DetalhesTratamentoResumo |
| condicao_slug, condicao_nome, tratamento_slug, nome | string | Slugs e nomes cadastrados |
| fabricante, principio_ativo, tipos | string, string, lista de strings | Tratamento e nomes de tipo_tratamento. Sem tipos exibir “Tratamento” |
| descricao, imagem | string, string? | Relação visível, descrição geral ou vazio. URL de imagem_detalhes ou imagem padrão local se ausente (5474–5511) |
| ef_solicitado, ef_slug | string? | Contexto e seleção acima |
| eficacia | objeto | explicacao string do template 5564–5568 e beneficios com cinco objetos ordenados |
| pesquisas | objeto | url string relativa, limite_inicial inteiro e evidencias em lista (5656–5793) |
| prazo | objeto? | min e max inteiros anuláveis, unidade e texto strings do tratamento geral |
| quando_usar | string | Tratamento geral, inclusive se existir texto na relação (5820–5842) |
| seguranca | lista de objetos | grupo e nome strings da tabela 5866–5895. indicado string original indicado_* e motivo string? de motivo_*, vazio vira null |
| contraindicacoes | lista de objetos | Relação contraindicacoes, nome e descricao strings, imagem string? (5944–5958) |
| custo | objeto | valor_brl string decimal? com duas casas, especificacao string e compra string? de custo_medicamento, especificacao_do_custo e link_para_compra_de_tratamento (6004–6033) |
| links | objeto | opiniao_especialista e genericos_similares são URLs string? (6059–6101) |
| alertas | string? | Campo plural do tratamento, 6138–6167 |
| reacoes_adversas | lista de objetos | Relação reacoes_adversas_detalhes, 6182–6209 |
| avaliacoes | objeto | Agregados por tratamento de Avaliacao, view 341–388 |

### Cartões e resultados de pesquisa

- `_montar_eficacias_cards` (view 40–155) usa classificar_tipo_eficacia_v2,
  ORDEM_EFICACIA_V2 e NOMES_EFICACIA_V2. Redução e eliminação temporárias,
  controle como redução persistente, remissão como eliminação persistente
  e cura. Prevenção não forma cartão. slug e nome são strings, ordem é inteiro,
  tem_dados é booleano. min e max são números percentuais anuláveis.
  min_str e max_str são strings anuláveis com vírgula e duas casas.
  Usar traços para cartão vazio. Não somar, ponderar ou normalizar as faixas.
- `EficaciaPorEvidencia.percentual_eficacia_calculado` (core/models.py 1135–1141)
  calcula beneficiados dividido por iniciantes vezes 100. Denominador não
  positivo resulta em 0. Os extremos de cada cartão consideram todos os
  resultados classificados do par. Um zero medido mantém tem_dados verdadeiro.
- Cada evidência inclui id inteiro, imagem string? de imagem_estudo e resultados
  em ordem percentual decrescente (tipo string do cadastro e percentual número).
  O primeiro é o destaque. Aqui aparecem também tipos sem cartão, como prevenção.
  Estudos sem resultados mantêm lista vazia. Participantes e rigor são inteiros
  de numero_participantes e rigor_da_pesquisa por estudo. A escala visual marca
  os níveis de 1 a 7 menores ou iguais ao rigor. Não usar a soma ou o máximo V4.
- publicacao é string? mês/ano de data_publicacao. A ordem usa a data completa
  decrescente, datas nulas no fim, depois ID decrescente (view 287–336).
  paises contém strings por get_nome_display. Mostrar os três primeiros e a
  quantidade restante. referencia string? vem de referencia_bibliografica,
  link string? de link_estudo e resumo string de descricao com truncatechars
  de 400 caracteres. O template cita titulo_estudo, ausente no model.
  O campo titulo é código interno e não substitui o título bibliográfico.
- O JS revela de uma vez as evidências após a quinta (6635–6654). Em telas
  até 640 px mantém os cinco cartões canônicos na ordem indicada (6803–6831).
  A tabela de segurança, as faixas e a escala de rigor já têm dados suficientes
  para desenho nativo. Não há série temporal, gráfico adicional ou posologia.

### Segurança, ausência de dados e privacidade

- O prazo usa prazo_efeito_faixa_formatada quando ambos existem, inclusive
  iguais. A propriedade concatena os limites sem testar nulos. Para evitar
  imprimir “None”, a API retorna só o texto do limite presente ou prazo null.
- A tabela usa o estilo afirmativo apenas para SIM. Para motivo ausente mostrar
  “-”. Reações seguem reacao_max decrescente. reacao tem os mesmos campos
  de uma contraindicação. min e max são números percentuais. frequencia é
  string de get_grau_comunalidade_display. faixa é a string do intervalo ou
  “< 0,01%” se qualquer extremo for zero, mesmo com máximo positivo.
- Avaliações retornam total inteiro incluindo registros sem estrelas, media
  numérica arredondada para uma casa sobre notas não nulas e estrelas_preenchidas
  inteiro de 0 a 5 arredondado sobre a média original. Sem notas a view usa 0.
  O template exibe comentários. A API limita essa seção aos agregados para
  proteger nomes e texto livre pessoal. Autores individuais também são omitidos.
- A página não aplica permissão premium aos dados mapeados. O rodapé promocional
  não concede direitos. Ficam de fora SEO, comentários administrativos, arquivos
  internos, publicidade, formulários, analytics e links fictícios para interações
  ou prescrição. Links externos de campos URL aceitam HTTP(S) sem usuário.
  Tratar texto como texto nativo, preservando quebras, sem interpretar HTML.
  Resolver imagens relativas contra a origem de mídia e a URL de pesquisas
  contra a origem web. Nunca repassar cabeçalhos de sessão para esses destinos.
- Listas vazias representam ausência de evidências, contraindicações ou reações.
  Usar aviso de ausência de dados, sem inferir segurança. Ocultar alertas vazios.
  Sem custo mostrar indisponível e preservar o valor zero quando cadastrado.

## Erros, desempenho e homologação

Exemplo de 404 para par indisponível.

```json
{"status":"error","code":"not_found","message":"Recurso não encontrado.","detail":"Recurso não encontrado."}
```

O tratador mobile mantém 401 invalid_session, 403 access_denied, 404 not_found,
405 method_not_allowed, 406 not_acceptable, 503 maintenance ou access_unavailable
e 500 internal_error. Caminhos fora dos conversores inteiros não chegam à view.

A consulta usa select_related para o par, reações e tipos de eficácia e
prefetch para coleções, países e resultados. Reutiliza resultados no resumo
e nos estudos, evitando a consulta por estudo da view. O teste prevê nove
consultas para um ou sete estudos e zero na serialização, fora autenticação.
Contagem confirmada pelos testes automatizados da suíte v2. Todo o conjunto é carregado em memória. Empates sem
ordem explícita na origem podem variar. Dois helpers privados da web precisam
de revisão se o site mudar.

Após autorização do ambiente local, executar as [suítes v2 e all](../../mobile_accounts/local_tests/README.md).
Comparar em sessão mobile válida com a página do mesmo par de slugs e ef.
Conferir também ef ausente, inválido e reconhecido sem dados, múltiplos
resultados, mais de cinco estudos, extremos nulos ou zero, publicação e
negação de acesso. Não registrar tokens, dados pessoais ou conteúdo clínico.

# Comparação de tratamentos · Telix Mobile v1

## Integração e homologação HTTP local

Use somente uma instância HTTP local com ambiente e banco previamente confirmados e autorizados, dados fictícios e sessão mobile válida. O executor de testes não mantém um servidor HTTP. Use o cliente autenticado habitual com o esquema `Token` e aceite JSON. Mantenha o valor da sessão fora de logs e exemplos. Ambas as operações usam MobileAPIView, MobileSessionAuthentication, MobileAccessPermission e `Cache-Control: no-store`.

1. Faça `GET /api/mobile/v1/conditions/5/comparison/treatments/` substituindo 5 pelo ID de uma condição elegível. O catálogo não aceita parâmetros. Confira o total e selecione dois IDs distintos. Com menos de dois, desabilite a ação de comparar.
2. Faça `GET /api/mobile/v1/conditions/5/comparison/?tratamento_1=12&tratamento_2=8` usando os IDs selecionados. Inverta os parâmetros de posição e confira a inversão das colunas, inclusive nas uniões. A ordem física das chaves na query é irrelevante.
3. Use os IDs para navegação e os caminhos relativos retornados na mesma origem mobile. Não envie `ef` nem `ef_slug`. Trate a imagem como URL de mídia ou null. Renderize nomes e textos como texto simples. Nunca teste presença de número por valor lógico.
4. Confira 400 repetindo um ID, 401 sem sessão e 404 para par indisponível. Recarregue o catálogo se a publicação mudar.

O ID de condição segue a rota inteira do Django. Zero ou valor acima de 9223372036854775807 resulta em 404. Segmentos que não casam com a rota ficam a cargo do roteador. Os dois IDs de query são obrigatórios, de 1 a 19 dígitos ASCII, positivos e limitados ao mesmo máximo. Repetições inclusive idênticas, desconhecidos e IDs numericamente iguais são inválidos.

## Catálogo · HTTP 200

Uma lista publicada com template `core/lista_tratamentos_v2.html` habilita a condição. Cada tratamento exige detalhe publicado nessa condição. Ambos os slugs precisam corresponder a `[-a-zA-Z0-9_]+`. A consulta elimina duplicação por tratamento e a ordenação usa nome e fabricante sem distinção de caixa, depois ID crescente. Sem paginação ou corte. Ocultação e falta de eficácia não impedem a seleção. A imagem vem de `obter_imagem_tratamento` (campo imagem), sem substituição por imagem_detalhes.

```json
{
  "application": "Telix Mobile",
  "api_version": "v1",
  "status": "success",
  "data": {
    "condicao": {
      "id": 5,
      "slug": "alfa",
      "nome": "Alfa"
    },
    "total": 2,
    "tratamentos": [
      {
        "tratamento_id": 12,
        "tratamento_slug": "beta",
        "condicao_id": 5,
        "condicao_slug": "alfa",
        "nome": "Beta",
        "fabricante": "Exemplo",
        "principio_ativo": "",
        "imagem": null
      },
      {
        "tratamento_id": 8,
        "tratamento_slug": "gama",
        "condicao_id": 5,
        "condicao_slug": "alfa",
        "nome": "Gama",
        "fabricante": "Exemplo",
        "principio_ativo": "",
        "imagem": null
      }
    ]
  }
}
```

## Comparação · HTTP 200

Exemplo fictício completo. O índice zero de tratamentos corresponde a tratamento_1. Os campos com sufixos 1 e 2 seguem essas posições.

```json
{
  "application": "Telix Mobile",
  "api_version": "v1",
  "status": "success",
  "data": {
    "condicao": {
      "id": 5,
      "slug": "alfa",
      "nome": "Alfa"
    },
    "tratamentos": [
      {
        "tratamento_id": 12,
        "tratamento_slug": "beta",
        "condicao_id": 5,
        "condicao_slug": "alfa",
        "nome": "Beta",
        "fabricante": "Exemplo",
        "principio_ativo": "",
        "imagem": null,
        "url_detalhes": "/api/mobile/v1/conditions/5/treatments/12/",
        "url_pesquisas": "/api/mobile/v1/conditions/5/treatments/12/research/",
        "prazo": {
          "min": 0,
          "max": null,
          "unidade": "dia",
          "texto": "A partir de 0 dias"
        },
        "eficacia": [
          {"id":"reducao_temporaria","nome":"Redução temporária dos sintomas","ordem":1,"disponivel":true,"min":0,"max":0,"min_str":"0,00%","max_str":"0,00%","fora_da_faixa":false},
          {"id":"eliminacao_temporaria","nome":"Eliminação temporária dos sintomas","ordem":2,"disponivel":false,"min":null,"max":null,"min_str":null,"max_str":null,"fora_da_faixa":false},
          {"id":"reducao_persistente","nome":"Redução persistente dos sintomas","ordem":3,"disponivel":false,"min":null,"max":null,"min_str":null,"max_str":null,"fora_da_faixa":false},
          {"id":"eliminacao_persistente","nome":"Eliminação persistente dos sintomas","ordem":4,"disponivel":false,"min":null,"max":null,"min_str":null,"max_str":null,"fora_da_faixa":false},
          {"id":"cura","nome":"Cura","ordem":5,"disponivel":false,"min":null,"max":null,"min_str":null,"max_str":null,"fora_da_faixa":false}
        ],
        "evidencias": {
          "quantidade_artigos": 1,
          "quantidade_participantes": 10,
          "rigor_maximo": 3
        },
        "seguranca": {
          "criancas_menores_12": false,
          "adolescentes_12_17": null,
          "idosos_65": null,
          "adultos": true,
          "lactantes": null,
          "gravidez": null
        },
        "contraindicacoes": [
          "Exemplo A"
        ],
        "custo": {
          "valor_brl": "0.00",
          "formatado": "R$ 0,00",
          "especificacao": ""
        }
      },
      {
        "tratamento_id": 8,
        "tratamento_slug": "gama",
        "condicao_id": 5,
        "condicao_slug": "alfa",
        "nome": "Gama",
        "fabricante": "Exemplo",
        "principio_ativo": "",
        "imagem": null,
        "url_detalhes": "/api/mobile/v1/conditions/5/treatments/8/",
        "url_pesquisas": "/api/mobile/v1/conditions/5/treatments/8/research/",
        "prazo": {
          "min": null,
          "max": null,
          "unidade": "dia",
          "texto": null
        },
        "eficacia": [
          {"id":"reducao_temporaria","nome":"Redução temporária dos sintomas","ordem":1,"disponivel":false,"min":null,"max":null,"min_str":null,"max_str":null,"fora_da_faixa":false},
          {"id":"eliminacao_temporaria","nome":"Eliminação temporária dos sintomas","ordem":2,"disponivel":false,"min":null,"max":null,"min_str":null,"max_str":null,"fora_da_faixa":false},
          {"id":"reducao_persistente","nome":"Redução persistente dos sintomas","ordem":3,"disponivel":false,"min":null,"max":null,"min_str":null,"max_str":null,"fora_da_faixa":false},
          {"id":"eliminacao_persistente","nome":"Eliminação persistente dos sintomas","ordem":4,"disponivel":false,"min":null,"max":null,"min_str":null,"max_str":null,"fora_da_faixa":false},
          {"id":"cura","nome":"Cura","ordem":5,"disponivel":false,"min":null,"max":null,"min_str":null,"max_str":null,"fora_da_faixa":false}
        ],
        "evidencias": {
          "quantidade_artigos": 0,
          "quantidade_participantes": null,
          "rigor_maximo": null
        },
        "seguranca": {
          "criancas_menores_12": false,
          "adolescentes_12_17": null,
          "idosos_65": null,
          "adultos": true,
          "lactantes": null,
          "gravidez": null
        },
        "contraindicacoes": [],
        "custo": {
          "valor_brl": null,
          "formatado": null,
          "especificacao": ""
        }
      }
    ],
    "contraindicacoes": [
      {
        "nome": "Exemplo A",
        "registrada_1": true,
        "registrada_2": false
      }
    ],
    "reacoes_adversas": [
      {"grau":"MUITO_COMUM","reacoes":[]},
      {
        "grau": "COMUM",
        "reacoes": [
          {
            "reacao_id": 6,
            "nome": "Exemplo B",
            "tratamento_1": {
              "min": 0,
              "max": 1.25,
              "texto": "0% a 1,25%"
            },
            "tratamento_2": null
          }
        ]
      },
      {"grau":"INCOMUM","reacoes":[]},
      {"grau":"RARA","reacoes":[]},
      {"grau":"MUITO_RARA","reacoes":[]},
      {"grau":"NENHUMA","reacoes":[]}
    ]
  }
}
```

## Erros

O handler mobile devolve o mesmo envelope das outras operações. Exemplo de HTTP 400 para IDs iguais.

```json
{
  "status": "error",
  "code": "invalid_request",
  "message": "Dados inválidos.",
  "detail": "Dados inválidos.",
  "errors": {
    "tratamento_2": [
      "Escolha tratamentos distintos."
    ]
  }
}
```

Use o código para decidir o fluxo. O campo errors aparece em falhas de validação. Outros casos incluem 401 invalid_session, 403 access_denied, 404 not_found para condição ou qualquer membro inelegível, 405 method_not_allowed e 503 maintenance ou access_unavailable. Não há indicação de qual publicação faltou.

## Regras e limites

- **Prazo** usa o resumo do tratamento. A página de detalhe atual não tem os campos procurados por obter_prazo_efeito. A relação TratamentoCondicao não fornece o prazo do comparador. Min e max são inteiros opcionais, unidade é o código armazenado e pode existir sem limites. O texto original preserva extremos iguais, intervalos e limites unilaterais. Sem unidade ou ambos os limites, texto é null.
- **Eficácia** usa os cinco grupos de get_grupos_fixos_eficacia_v2, classificar_tipo_eficacia_v2 e categoria_segmento. Prevenção e tipos desconhecidos ficam fora. Em cada lista publicada elegível valem tipos_eficacia ou, se vazio, tipo_eficacia legado. Excluem-se os ocultos daquela página. Exige-se relação com aparecer_na_lista e filtro_relacao_condicao (ID, slug, nome ou condition não vazio). Isso permite relação homônima como na web. Detalhes e evidências exigem sempre o ID exato da condição.
- Cada resultado usa percentual_eficacia_calculado do model, participantes com benefício divididos pelos que iniciaram, vezes 100, ou zero se o denominador não for positivo. O menor mínimo e maior máximo da união preservam todos os extremos. Zero tem dados. Ausência implica disponivel falso e limites e textos nulos. Fora de 0 a 100, fora_da_faixa sinaliza problema de qualidade e os números permanecem intactos. Não há média, ranking ou inferência de superioridade.
- **Evidências** incluem todos os artigos do par, independentemente do benefício. Cada PK conta uma vez. Soma de inteiros não negativos preserva zero e não representa pessoas únicas. Rigor é o máximo entre 1 e 7. Sem valores válidos a respectiva agregação é null. Os campos do modelo são inteiros, impossibilitando texto inválido em registros regulares.
- **Segurança** segue obter_seguranca e o template. Sim, true e 1 são afirmativos. Não, nao, false e 0 são negativos. Ignoram-se caixa e espaços externos. Desconhecido vira null. Gravidez corresponde a gestantes.
- **Contraindicações** preservam as listas individuais. A união remove espaços externos, decompõe em NFD, remove U+0300 a U+036F e converte para minúsculas. A grafia da segunda coluna prevalece em colisões. A ordenação por chave normalizada pode diferir da colação pt-BR do navegador. Registrada falsa indica somente falta de registro. A interface deve mostrar “Sem registro”, sem inferir autorização de uso como faz o site.
- **Reações** são agrupadas pelo código em maiúsculas e ID (nome sem espaços externos em minúsculas se faltar ID). Graus não reconhecidos ficam fora, como no template. NENHUMA significa sem classificação. O mesmo ID pode ocupar vários graus. Repetições no mesmo grau e lado usam o último registro por PK crescente, tornando determinística a sobrescrita do mapa web. Uma coluna null indica falta de registro naquele grupo. Dois limites nulos geram texto null em vez do travessão web. Um limite ou extremos iguais geram um percentual. Intervalos têm dois percentuais, com até duas casas. Zero não garante ausência de risco. Não há risco consolidado.
- **Custo** usa decimal serializado como string com duas casas e a apresentação de obter_valores_tratamento. Sem valor, ambos os campos monetários são null. A especificação é mantida sem conversões de período ou dose.

## Consultas e verificação

O catálogo seleciona somente a condição e os campos de identificação dos tratamentos. O par é filtrado no SQL antes da montagem clínica. As relações, tipos e ocultações são carregados em lote com select_related e prefetch_related. A união dos tipos permitidos por tratamento equivale a obter os extremos por página e depois consolidá-los, pois repetir um resultado não muda os extremos. Isso evita chamar montar_segmentos_lista_v2 para todos os tratamentos e construir links web de filtros. A leitura de eficácia seleciona somente os campos da fórmula e as chaves necessárias. A agregação por tratamento diretamente nos artigos evita multiplicação por desfechos. Contraindicações e reações são lidas em lote.

A suíte comparison compara a saída com segmentos web e funções originais de resumo, prazo, reações e contraindicações. O cenário de volume mede consultas com 1 e 32 estudos, restrições e reações, acrescenta tratamentos externos e verifica os IDs processados pela fórmula. Frequências nulas são exercitadas em memória porque as colunas atuais não aceitam null.

### Execução manual anterior à correção 09B.2

O [executor local isolado](../../mobile_accounts/local_tests/README.md) executou 16 testes de `comparison` em 16,061 s. Foram 15 aprovações e uma falha em `test_access_denied`. Os testes de paridade clínica e de desempenho passaram. O banco temporário foi removido. O código de saída não foi informado.

| Volume por cenário | Consultas do catálogo | Consultas da comparação | Consultas da serialização |
|---:|---:|---:|---:|
| 1 | 2 | 10 | 0 |
| 32 | 2 | 10 | 0 |

A quantidade de consultas permaneceu constante nos dois volumes medidos. A medição cobre os serviços e a serialização, sem a autenticação HTTP.

### Correção 09B.2 e regressão confirmada

A primeira requisição após a perda do grupo retorna 403 `access_denied` e revoga todas as sessões do perfil. O teste reutilizava a sessão revogada na segunda rota e recebia 401 `invalid_session`. Agora o teste restabelece o grupo, emite uma nova sessão e remove o grupo novamente antes de verificar o 403 na segunda rota. O teste separado de sessão ausente, inválida ou revogada continua exigindo 401 nas duas rotas.

O ajuste ficou restrito ao teste. A autenticação centralizada e as permissões permaneceram intactas. O teste passou a verificar a perda de acesso com sessões independentes.

~~~diff
     def test_access_denied(self):
         self.user.groups.remove(self.group)
-        for path in self.paths:
-            self.assert_error(self.request_session(self.token, path), 403, "access_denied")
+        self.assert_error(self.request_session(self.token, self.catalog), 403, "access_denied")
+
+        # A primeira negação revoga todas as sessões do perfil.
+        self.user.groups.add(self.group)
+        token = self.issue()
+        self.user.groups.remove(self.group)
+        self.assert_error(self.request_session(token, self.path + self.query), 403, "access_denied")
~~~

Resultados informados após a execução manual no PowerShell com o executor isolado

| Suíte | Aprovados / executados | Falhas | Tempo | Saída | Banco descartável |
|---|---:|---:|---:|---:|---|
| `comparison` | 16/16 | 0 | 13,063 s | 0 | Removido |
| `all` | 162/162 | 0 | 131,857 s | 0 | Removido |

A regressão completa inclui a suíte de comparação. A paridade clínica passou e as contagens da tabela anterior foram confirmadas nos dois volumes. Esses tempos são das suítes e não medem a latência HTTP.

Para repetir em ambiente autorizado, na raiz do backend, executar a segunda linha somente após aprovação da primeira suíte.

~~~powershell
.\fhir_system\venv\Scripts\python.exe -I -B .\fhir_system\mobile_accounts\local_tests\run.py comparison
.\fhir_system\venv\Scripts\python.exe -I -B .\fhir_system\mobile_accounts\local_tests\run.py all
~~~

## Homologação HTTP local 09B.3 · consolidada na 09B.4

O relatório local de 18/12/2026 registrou **17 chamadas, zero falhas e `Cache-Control: no-store` em 17/17 respostas**, inclusive erros, login e logout. O cliente usou `http://127.0.0.1:8000` e a condição Enxaqueca (ID 8, slug `enxaqueca`). Os resultados descrevem o cadastro local no momento da execução. Não constituem validação médica dos dados.

| GET após `/api/mobile/v1/conditions/8/comparison/` | HTTP | Tempo (ms) | Corpo JSON (bytes) |
|---|---:|---:|---:|
| `treatments/` | 200 | 136,169 | 4.417 |
| `?tratamento_1=14&tratamento_2=13` | 200 | 394,340 | 5.435 |
| `?tratamento_1=13&tratamento_2=14` | 200 | 156,331 | 5.435 |

Cada tempo mede uma única requisição até a leitura integral do corpo, antes da interpretação do JSON. Os tamanhos excluem cabeçalhos. A diferença entre as duas ordens não permite atribuir causa nem estimar latência média. O relatório não contém tempos ou tamanhos das demais chamadas.

| Demais cenários do roteiro | Chamadas | HTTP | Código de erro |
|---|---:|---:|---|
| Login e logout | 2 | 200 | — |
| Catálogo e comparação sem autenticação | 2 | 401 | `invalid_session` |
| IDs iguais, ambos ausentes, primeiro ausente, segundo ausente, texto inválido, zero, acima do limite, repetido e parâmetro desconhecido | 9 | 400 | `invalid_request` |
| ID fora do catálogo | 1 | 404 | `not_found` |

### Catálogo de Enxaqueca

Foram retornados 15 IDs distintos na ordem abaixo. O nome do ID 15 foi transcrito literalmente.

| ID | Tratamento |
|---:|---|
| 6 | Acupuntura |
| 12 | Amitriptilina |
| 2 | Cefaliv |
| 5 | Cefaly |
| 11 | Dexametasona |
| 15 | Ibuprofenosaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa |
| 8 | Magnésio |
| 3 | Maxalt |
| 10 | Metoclopramida |
| 9 | Metoprolol |
| 1 | Naramig |
| 7 | Riboflavina |
| 4 | Sumax |
| 14 | Topamax |
| 13 | Ubrelvy |

### Dados do par observado

A consulta direta devolveu [14, 13] e a inversa [13, 14]. Os objetos completos trocaram de posição. As quatro linhas de contraindicações e as onze de reações mantiveram as respectivas associações após a troca das colunas.

| Campo | Topamax (14) | Ubrelvy (13) |
|---|---|---|
| Slug | topamax | ubrelvy |
| Fabricante | Janssen / Eurofarma | AbbVie |
| Princípio ativo | Topiramato | Ubrogepant |
| Prazo para efeito | 3 semanas a 8 semanas | 1 hora a 2 horas |
| Artigos | 1 | 1 |
| Soma de participantes | 469 | 1.686 |
| Rigor máximo | 6 de 7 | 6 de 7 |
| Custo | R$ 353,96 (`"353.96"`) | R$ 6.100,00 (`"6100.00"`) |
| Especificação do custo | `""` | `""` |

Os valores seguintes usam a formatação do servidor. Quando os extremos coincidem, o valor aparece uma vez. O travessão indica categoria indisponível, com limites e textos nulos.

| Ordem e categoria | Topamax | Ubrelvy |
|---|---|---|
| 1. Redução temporária dos sintomas | 87,50% | 88,97% |
| 2. Eliminação temporária dos sintomas | — | — |
| 3. Redução persistente dos sintomas | 85,00% a 98,75% | 83,04% |
| 4. Eliminação persistente dos sintomas | — | — |
| 5. Cura | — | — |

Os seis indicadores reproduzem o cadastro. Não são recomendações de uso.

| Grupo | Topamax | Ubrelvy |
|---|---|---|
| Crianças menores de 12 anos | `false` | `false` |
| Adolescentes de 12 a 17 anos | `true` | `true` |
| Idosos (65+) | `true` | `true` |
| Adultos | `true` | `true` |
| Lactantes | `false` | `false` |
| Gestantes | `false` | `true` |

| Contraindicação | Topamax | Ubrelvy |
|---|---|---|
| Doença de Parkinson | Registrada | Sem registro |
| Grave insuficiência renal | Registrada | Sem registro |
| Hipersensibilidade ao Haloperidol | Registrada | Sem registro |
| Hipertensão grave | Registrada | Sem registro |

“Sem registro” indica apenas ausência de vínculo. Nas reações, o travessão representa coluna nula naquele grau, sem inferência de frequência zero.

| Grau | ID | Reação | Topamax | Ubrelvy |
|---|---:|---|---|---|
| `MUITO_COMUM` | 6 | Parestesia | 35,7% a 50% | — |
| `COMUM` | 15 | Anorexia | 3,5% a 7,5% | — |
| `COMUM` | 18 | Ansiedade | 4% a 5,3% | — |
| `COMUM` | 12 | Boca seca | — | 0,6% a 2,1% |
| `COMUM` | 19 | Depressão | 3,5% a 7% | — |
| `COMUM` | 14 | Derrame pericárdico | — | 0,2% |
| `COMUM` | 17 | Insônia | 4,8% a 7% | — |
| `COMUM` | 2 | Naúsea e vômito | — | 1,7% a 4,1% |
| `COMUM` | 16 | Perda de apetite | 5,7% a 7% | — |
| `COMUM` | 10 | Sonolência | 6,2% a 6,8% | 0,6% a 2,5% |
| `INCOMUM` | 13 | Apendicite | — | 0,2% |

`RARA`, `MUITO_RARA` e `NENHUMA` retornaram listas vazias. O contrato mantém os seis grupos. Sonolência aparece em uma única linha com as duas frequências.

### Qualidade e limites da homologação

- O nome do ID 15 tem um sufixo repetitivo. Há marcadores `ND` e `nd` em campos de identificação dos IDs 6 e 5. A API preserva esses textos.
- Revisar com a equipe responsável o vínculo “Hipersensibilidade ao Haloperidol” em Topamax, cujo princípio ativo registrado é Topiramato. O relatório não permite determinar a origem ou a validade clínica do vínculo.
- Em Ubrelvy, derrame pericárdico e apendicite apresentam 0,2% em graus diferentes. Conferir a classificação de origem. A API mantém o grau cadastrado. O indicador de gravidez e a lista vazia de contraindicações não autorizam uso.
- Ambos os custos têm especificação vazia. Não há base para converter os preços em valores por dose, período ou unidade.
- Nenhuma categoria teve `fora_da_faixa=true`. Todas as frequências informadas ficaram entre 0 e 100%. O par não apresentou percentuais zero ou fora da faixa. A distinção de zero e ausência e a sinalização de eficácia fora da faixa foram verificadas nos testes controlados.
- A comparação não classifica superioridade nem recomenda tratamento. A homologação verificou a consistência do contrato local, sem auditoria das fontes clínicas ou testes de carga.

### Contrato de integração confirmado

Os exemplos JSON completos de catálogo, comparação e erro nas seções anteriores definem o formato com dados fictícios. Na resposta homologada, `data.condicao` identifica a condição. O catálogo inclui `data.total` e `data.tratamentos[]`. A comparação inclui exatamente duas entradas em `data.tratamentos`, além de `data.contraindicacoes[]` e `data.reacoes_adversas[]`. A posição de cada lado acompanha os parâmetros, sem reordenação por resultado. Os IDs devem ser obtidos a cada seleção, sem fixar os valores desta homologação.

Cada tratamento fornece `imagem`, `url_detalhes` e `url_pesquisas` na comparação. Para os IDs 14 e 13 os caminhos de navegação foram `/api/mobile/v1/conditions/8/treatments/{id}/` e o mesmo caminho com `research/`. Use `min_str` e `max_str` para exibição, mantendo os limites numéricos originais. Por exemplo, a redução temporária de Ubrelvy retornou `88.96797153024912` nos dois limites e `88,97%` nos dois textos.

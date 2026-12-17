# Home do Telix Mobile • v1

`GET /api/mobile/v1/home/` entrega o catálogo completo da Home em duas listas.
Envie a sessão mobile no cabeçalho `Authorization` com o esquema `Token`.
Aplicam-se as [regras de acesso mobile](AUTENTICACAO.md), incluindo usuário
ativo, perfil aprovado, e-mail confirmado e grupo autorizado. Sessão web
não concede acesso. A resposta mantém `Cache-Control: no-store`.
Sessão ausente ou inválida retorna 401, acesso negado 403 e manutenção 503
para uma sessão válida. Erros mantêm o formato mobile.

## Exemplo fictício de sucesso (HTTP 200)

```json
{
  "application": "Telix Mobile",
  "api_version": "v1",
  "status": "success",
  "data": {
    "condicoes_home": [
      {"id": 17, "slug": "alfa", "nome": "Alfa", "url": "/alfa/"}
    ],
    "tratamentos_home": [
      {
        "tratamento_id": 42,
        "tratamento_slug": "produto-x",
        "condicao_id": 17,
        "condicao_slug": "alfa",
        "nome": "Produto X",
        "fabricante": "Laboratório A",
        "condicao": "Alfa",
        "label": "Produto X — Laboratório A",
        "ef_slug": "cura",
        "url": "/tratamentos-v2/alfa/produto-x/?ef=cura",
        "url_pesquisas": "/pesquisas-e-artigos-sobre-tratamentos/alfa/produto-x?ef=cura"
      }
    ]
  }
}
```

## Campos e relações

O envelope preserva três strings (`application`, `api_version`, `status`)
e o objeto `data`. Cada coleção contém objetos com os campos abaixo.

| Coleção | Campos | Tipo JSON | Origem |
| --- | --- | --- | --- |
| condicoes_home | nome, url | string | Preservados |
| condicoes_home | id | inteiro | Novo, PK de CondicaoSaude |
| condicoes_home | slug | string | Novo, slug da condição |
| tratamentos_home | nome, fabricante, condicao, label, ef_slug, url, url_pesquisas | string | Preservados |
| tratamentos_home | tratamento_id, condicao_id | inteiro | Novos, PKs de DetalhesTratamentoResumo e CondicaoSaude |
| tratamentos_home | tratamento_slug, condicao_slug | string | Novos, slugs dos respectivos registros |

Cada associação é única por `(tratamento_id, condicao_id)`. Nomes podem se
repetir. Quando a condição consta nas duas coleções, `condicao_id` corresponde
a `id`. As coleções têm critérios independentes e podem ficar vazias (`[]`).
Uma condição sem tratamentos continua selecionável para a listagem.
Um detalhe elegível pode não ter condição na primeira coleção.

## Seletores locais

- **Doenças e sintomas** — use `condicoes_home` e guarde o `id` selecionado.
- **Tratamentos** — agrupe por `tratamento_id`, exiba `label` e obtenha as
  condições pelos pares desse tratamento.
- **Artigos científicos** — filtre `tratamentos_home` por `url_pesquisas`
  não vazia, agrupe por `condicao_id` e ofereça os tratamentos do grupo.
  A URL indica a rota disponível, sem garantir a existência de artigos.

Sem opções para o filtro, esvazie a seleção dependente. Não relacione por
nome ou interpretação de URL. A Home não faz busca remota, normalização,
comparação nem consultas clínicas das telas de destino.

## Elegibilidade e limites

- Condições exigem página publicada no template
  `core/lista_tratamentos_v2.html` e slug presente. A lista é única por PK,
  ordenada por nome. A rota web `pagina_lista_v2` aponta para a lista V4.
- Tratamentos exigem detalhe publicado, ambos os slugs e evidência do par
  com benefício aceito por `classificar_tipo_eficacia_v2`. Cura é aceita.
  Prevenção sozinha não qualifica. Não se aplicam filtros da lista V4.
  Ordem por nome do tratamento, fabricante e nome da condição.
- `fabricante` é aparado e pode ser vazio. Nesse caso `label` contém só o nome.
  As URLs de detalhe e pesquisa preservam `?ef=` com o mesmo `ef_slug`.
  Se a rota de pesquisa não puder ser resolvida, `url_pesquisas` vale `""`.
- O serviço agrupa categorias em memória por requisição. Se houver várias
  categorias válidas distintas no mesmo par, repete a consulta original
  e usa o primeiro benefício reconhecido. Não há ordem explícita entre
  evidências ou eficácias. A escolha pode variar e esses pares ainda geram
  consultas adicionais. A contagem de consultas do serviço exclui autenticação.

A [suíte local](../../mobile_accounts/local_tests/README.md) aceita `home`
ou `all`. O laboratório usa padrões de URL locais para testar a reversão,
sem carregar a configuração do site.

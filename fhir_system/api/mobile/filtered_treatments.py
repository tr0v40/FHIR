"""Lista unificada de TratamentosUnificados.js com consultas agrupadas por condição."""

from collections import defaultdict
from re import fullmatch, sub
from unicodedata import normalize
from urllib.parse import urlencode

from django.db.models import Exists, OuterRef, Prefetch
from django.http import Http404
from django.urls import reverse
from rest_framework.exceptions import ValidationError

from api.views import obter_indicadores_lista_v4
from core.models import (
    Contraindicacao, DetalhesTratamentoResumo, EficaciaPorEvidencia, PaginaDetalheTratamento,
    PaginaListaTratamento, TipoTratamento, TratamentoCondicao,
)
from core.public_views_detalhes2 import _montar_eficacias_cards
from core.public_views_listas2 import (
    classificar_tipo_eficacia_v2, get_grupos_fixos_eficacia_v2,
    get_tipo_filtro_react_v2, get_tipos_pagina_v2,
)
from core.public_views_listas4 import LIMITE_INICIAL_V4, MAPA_BENEFICIOS_V4, TEMPLATE_ORIGEM

from .filter_serializers import CRITERIOS, ORDENS, PUBLICOS
from .treatments import _prazo


def _normalizar(texto):
    return sub(r"[\u0300-\u036f]", "", normalize("NFD", texto or "")).lower().strip()


def _minutos(t):
    # durationMinutes: a lista unificada não anota prazo_medio_minutos.
    minimo, maximo = t.prazo_efeito_min, t.prazo_efeito_max
    if minimo is None and maximo is None:
        return None
    fatores = {"segundo": 1 / 60, "minuto": 1, "hora": 60, "dia": 1440,
               "semana": 10080, "sessao": 10080}
    media = (minimo + maximo) / 2 if None not in (minimo, maximo) else (
        minimo if minimo is not None else maximo
    )
    return media * fatores.get(_normalizar(t.prazo_efeito_unidade), 1)


def _pagina(condicao_id):
    if not 0 < condicao_id <= 2**63 - 1:
        raise Http404
    try:
        pagina = PaginaListaTratamento.objects.select_related("condicao_saude", "tipo_eficacia").get(
            condicao_saude_id=condicao_id, publicada=True, template=TEMPLATE_ORIGEM,
        )
    except (PaginaListaTratamento.DoesNotExist, PaginaListaTratamento.MultipleObjectsReturned):
        # A API web exige uma página única. Não combinar configurações de publicação.
        raise Http404 from None
    if not fullmatch(r"[-a-zA-Z0-9_]+", pagina.condicao_saude.slug or ""):
        raise Http404
    return pagina


def _segmentos(pagina):
    """Preserva o SELECT DISTINCT de cada segmento, inclusive a entrada dos empates."""
    condicao = pagina.condicao_saude
    grupos = get_grupos_fixos_eficacia_v2()
    for tipo in get_tipos_pagina_v2(pagina):
        categoria = classificar_tipo_eficacia_v2(tipo)
        if categoria:
            grupos[categoria["slug"]]["tipos"].append(tipo)

    segmentos = {}
    for slug, grupo in grupos.items():
        tipos = grupo["tipos"]
        if not tipos:
            continue
        ids = list(EficaciaPorEvidencia.objects.filter(
            tipo_eficacia__in=tipos, evidencia__condicao_saude=condicao,
        ).values_list("evidencia__tratamento_id", flat=True).distinct())
        if not ids:
            continue
        destino = get_tipo_filtro_react_v2(condicao, slug, tipos) if slug in MAPA_BENEFICIOS_V4 else None
        segmentos[slug] = {"ids": ids, "tipos": tipos, "ef": getattr(destino, "slug", None) or slug}
    return segmentos


def _tratamentos(pagina, segmentos):
    """Carrega o par exato, sem aceitar o fallback web para condições homônimas."""
    condicao = pagina.condicao_saude
    ids = {pk for segmento in segmentos.values() for pk in segmento["ids"]}
    publicado = PaginaDetalheTratamento.objects.filter(
        tratamento_id=OuterRef("pk"), condicao=condicao, publicada=True,
    )
    relacoes = TratamentoCondicao.objects.filter(
        condicao=condicao, aparecer_na_lista=True,
    ).only("tratamento_id", "descricao")
    registros = (
        DetalhesTratamentoResumo.objects.filter(Exists(publicado), pk__in=ids)
        .exclude(pk__in=pagina.tratamentos_ocultos.values("pk"))
        .only("nome", "slug", "descricao", "fabricante", "principio_ativo", "imagem",
              "custo_medicamento", "prazo_efeito_min", "prazo_efeito_max", "prazo_efeito_unidade",
              *(f"indicado_{p}" for p in PUBLICOS if p != "todos"))
        .prefetch_related(
            Prefetch("condicoes_relacionadas", queryset=relacoes, to_attr="relacoes_visiveis"),
            Prefetch("contraindicacoes", queryset=Contraindicacao.objects.only("nome"), to_attr="restricoes"),
            Prefetch("tipo_tratamento", queryset=TipoTratamento.objects.only("nome")),
        )
    )
    return {t.pk: t for t in registros if t.relacoes_visiveis}


def _faixas(condicao, segmentos, tratamentos):
    # Apenas os tipos da página entram no helper clínico, sem incluir ocorrências
    # de tipos não configurados que por acaso tenham a mesma classificação.
    tipos = [tipo for seg in segmentos.values() for tipo in seg["tipos"]]
    resultados = EficaciaPorEvidencia.objects.filter(
        evidencia__condicao_saude=condicao, evidencia__tratamento_id__in=tratamentos.keys(),
        tipo_eficacia__in=tipos,
    ).select_related("evidencia", "tipo_eficacia").only(
        "evidencia__tratamento_id", "tipo_eficacia__tipo_eficacia", "tipo_eficacia__slug",
        "participantes_com_beneficio", "participantes_iniciaram_tratamento",
    )
    por_id = defaultdict(list)
    for resultado in resultados:
        por_id[resultado.evidencia.tratamento_id].append(resultado)
    return {
        pk: {card["slug"]: card for card in _montar_eficacias_cards(valores) if card["tem_dados"]}
        for pk, valores in por_id.items()
    }


def _consolidar(segmentos, faixas):
    # O Map do React conserva a primeira posição do ID, mesmo se uma eficácia
    # maior aparecer em um segmento posterior.
    cards = {}
    for slug, segmento in segmentos.items():
        if slug not in MAPA_BENEFICIOS_V4:
            continue
        grupo, nivel = MAPA_BENEFICIOS_V4[slug]
        ids = [pk for pk in segmento["ids"] if slug in faixas.get(pk, {})]
        ids.sort(key=lambda pk: faixas[pk][slug]["max"], reverse=True)
        for pk in ids:
            if pk not in cards:
                cards[pk] = {
                    "ef_slug": segmento["ef"],
                    "eficacias": {
                        "melhora_duradoura": {"bom": None, "otimo": None},
                        "crise": {"bom": None, "otimo": None},
                    },
                }
            cards[pk]["eficacias"][grupo.replace("-", "_")][nivel] = {
                **faixas[pk][slug], "beneficio_slug": slug,
            }
    return cards


def _opcoes(tratamentos):
    # A web deduplica opções por texto exato antes de normalizar a comparação.
    nomes = {}
    for t in tratamentos.values():
        for c in t.restricoes:
            if c.nome:
                nomes[c.nome] = min(c.pk, nomes.get(c.nome, c.pk))
    return [{"id": nomes[nome], "nome": nome} for nome in sorted(nomes, key=_normalizar)]


def _filtrar(cards, tratamentos, opcoes, params):
    nomes = {c["id"]: _normalizar(c["nome"]) for c in opcoes}
    if set(params["contraindicacao"]) - nomes.keys():
        raise ValidationError({"contraindicacao": ["Opção indisponível para esta condição."]})
    excluidas = {nomes[pk] for pk in params["contraindicacao"]}
    publico = params["publico"]
    selecionados = []
    for pk in cards:
        t = tratamentos[pk]
        if publico != "todos":
            indicacao = _normalizar(getattr(t, f"indicado_{publico}"))
            if indicacao not in {"sim", "s", "true", "1", "yes"}:
                continue
        if not any(_normalizar(c.nome) in excluidas for c in t.restricoes if c.nome):
            selecionados.append(pk)
    return selecionados


def _ordenar(ids, params, tratamentos, cards, indicadores):
    criterio = params["ordenar"]
    if criterio == "nenhuma":
        return

    def valor(pk):
        if criterio == "custo":
            return tratamentos[pk].custo_medicamento
        if criterio == "prazo":
            return _minutos(tratamentos[pk])
        if criterio == "risco":
            return indicadores[pk]["risco_reacao_adversa"]
        return max(f["max"] for grupo in cards[pk]["eficacias"].values() for f in grupo.values() if f)

    def chave(pk):
        numero = valor(pk)
        if numero is None:
            return (True, None)
        return (False, numero if params["ordem"] == "asc" else -numero)

    ids.sort(key=chave)


def _item(posicao, tratamento, condicao, card, indicadores):
    urls = {"url_detalhes": None, "url_pesquisas": None}
    if fullmatch(r"[-a-zA-Z0-9_]+", tratamento.slug or ""):
        ids = {"condicao_id": condicao.pk, "tratamento_id": tratamento.pk}
        query = "?" + urlencode({"ef": card["ef_slug"]})
        urls["url_detalhes"] = reverse("mobile-treatment-detail", kwargs=ids) + query
        urls["url_pesquisas"] = reverse("mobile-treatment-research", kwargs=ids) + query
    return {
        **card, **urls, "obj": tratamento, "condicao": condicao, "tratamento_id": tratamento.pk,
        "descricao_lista": tratamento.relacoes_visiveis[0].descricao or tratamento.descricao or "",
        "prazo": _prazo(tratamento),
        "participantes_v4": indicadores["participantes"], "rigor_v4": indicadores["rigor"],
        "contraindicacoes": indicadores["total_contraindicacoes"],
        "reacoes_adversas": indicadores["total_reacoes_adversas"],
        "risco_v4": indicadores["risco_reacao_adversa"],
        "posicao_global_v4": posicao, "visivel_inicial_v4": posicao <= LIMITE_INICIAL_V4,
    }


def get_filtered_treatments(condicao_id, params):
    pagina = _pagina(condicao_id)
    condicao = pagina.condicao_saude
    segmentos = _segmentos(pagina)
    tratamentos = _tratamentos(pagina, segmentos)
    faixas = _faixas(condicao, segmentos, tratamentos)
    cards = _consolidar(segmentos, faixas)
    opcoes = _opcoes(tratamentos)
    ids = _filtrar(cards, tratamentos, opcoes, params)
    indicadores = obter_indicadores_lista_v4(ids, condicao)
    _ordenar(ids, params, tratamentos, cards, indicadores)
    return {
        "condicao": condicao,
        "opcoes": {"publico": PUBLICOS, "ordenar": CRITERIOS, "ordem": ORDENS, "contraindicacoes": opcoes},
        "aplicados": params,
        "total": len(cards), "total_filtrado": len(ids), "limite_inicial": LIMITE_INICIAL_V4,
        "tratamentos": [
            _item(i, tratamentos[pk], condicao, cards[pk], indicadores[pk])
            for i, pk in enumerate(ids, start=1)
        ],
    }

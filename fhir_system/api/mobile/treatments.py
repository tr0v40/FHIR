"""Adaptação mobile da lista V4, sem renderização ou contexto do site."""

from re import fullmatch
from urllib.parse import urlencode

from django.db.models import Count
from django.http import Http404
from django.urls import reverse

from core.models import DetalhesTratamentoResumo, PaginaListaTratamento
from core.public_views_listas2 import montar_segmentos_lista_v2
from core.public_views_listas4 import (
    LIMITE_INICIAL_V4, TEMPLATE_ORIGEM, complementar_indicadores_v4,
    montar_listas_v4, preparar_paginacao_v4,
)


# Ações do rodapé de cada grupo em lista_tratamentos_v4.html.
ACOES = {
    "crise": (("filtro", "seguranca"), ("filtro", "contraindicacao")),
    "melhora-duradoura": (
        ("ordenar", "custo"), ("ordenar", "prazo"), ("ordenar", "risco"),
        ("filtro", "seguranca"),
    ),
}


def _contagens(listas):
    ids = {item["tratamento_id"] for lista in listas for item in lista["itens"]}
    # Contar os vínculos individualmente, mesmo com várias linhas dos dois lados.
    registros = DetalhesTratamentoResumo.objects.filter(pk__in=ids).values("pk").annotate(
        contra=Count("contraindicacoes", distinct=True),
        reacoes=Count("reacoes_adversas_detalhes", distinct=True),
    )
    return {r["pk"]: (r["contra"], r["reacoes"]) for r in registros}


def _prazo(tratamento):
    minimo = tratamento.prazo_efeito_min
    maximo = tratamento.prazo_efeito_max
    if minimo is None and maximo is None:
        return None
    partes = []
    if minimo is not None:
        partes.append(tratamento.prazo_efeito_min_formatado)
    if maximo is not None and maximo != minimo:
        partes.append(tratamento.prazo_efeito_max_formatado)
    return {
        "min": minimo, "max": maximo, "unidade": tratamento.prazo_efeito_unidade,
        "texto": " a ".join(partes),
    }


def _completar_card(item, condicao, contagens):
    tratamento = item["obj"]
    item["condicao"] = condicao
    item["contraindicacoes"], item["reacoes_adversas"] = contagens[tratamento.pk]
    item["prazo"] = _prazo(tratamento)
    item["ef_slug"] = (item["bom"] or item["otimo"])["beneficio_slug"]
    item["url"] = None
    if fullmatch(r"[-a-zA-Z0-9_]+", tratamento.slug or ""):
        detalhe = reverse("pagina_detalhe_tratamento_v2", kwargs={
            "condicao_slug": condicao.slug, "tratamento_slug": tratamento.slug,
        })
        item["url"] = detalhe + "?" + urlencode({"ef": item["ef_slug"]})


def get_treatments(condicao_id):
    if not 0 < condicao_id <= 2**63 - 1:
        raise Http404
    pagina = (
        PaginaListaTratamento.objects
        .select_related("condicao_saude", "tipo_eficacia")
        .filter(condicao_saude_id=condicao_id, publicada=True, template=TEMPLATE_ORIGEM)
        .first()
    )
    if not pagina or not fullmatch(r"[-a-zA-Z0-9_]+", pagina.condicao_saude.slug or ""):
        raise Http404
    condicao = pagina.condicao_saude
    segmentos = montar_segmentos_lista_v2(pagina, condicao)
    if not segmentos:
        raise Http404
    listas = montar_listas_v4(segmentos)
    complementar_indicadores_v4(listas, condicao)
    total = preparar_paginacao_v4(listas)
    contagens = _contagens(listas)
    filtros = reverse("tratamentos_dinamicos_unificados", kwargs={"condicao_slug": condicao.slug})
    for lista in listas:
        lista["acoes"] = [
            {"parametro": chave, "valor": valor,
             "url": filtros + "?" + urlencode({"grupo": lista["slug"], chave: valor})}
            for chave, valor in ACOES[lista["slug"]]
        ]
        for item in lista["itens"]:
            _completar_card(item, condicao, contagens)
    return {
        "condicao": condicao,
        "titulo": f"Tratamentos para {condicao.nome.lower()}",
        "introducao": (
            "Classificados por tipo de benefício obtido pelos pacientes com o uso dos "
            "tratamentos, com base em pesquisas científicas, e ordenados por eficácia."
        ),
        "grupos": listas,
        "total": total,
        "limite_inicial": LIMITE_INICIAL_V4,
        "url_filtros": filtros,
    }

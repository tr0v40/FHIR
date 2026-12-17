"""Pesquisas públicas do par. O parâmetro ef só acompanha o retorno à V2."""

from urllib.parse import urlencode

from django.urls import reverse

from .treatment_detail import _estudos, _pagina_publicada


def get_research(condicao_id, tratamento_id, ef=None):
    pagina = _pagina_publicada(condicao_id, tratamento_id, carregar_detalhes=False)
    estudos = _estudos(pagina.condicao, pagina.tratamento)

    # Tipos reais encontrados, inclusive os que não formam cartões da V2.
    tipos = {}
    for estudo in estudos:
        for resultado in estudo.resultados:
            tipos.setdefault(resultado.tipo_eficacia_id, resultado.tipo_eficacia)

    solicitado = (ef or "").strip().lower()
    detalhes = reverse("mobile-treatment-detail", kwargs={
        "condicao_id": pagina.condicao_id, "tratamento_id": pagina.tratamento_id,
    })
    if solicitado:
        detalhes += "?" + urlencode({"ef": solicitado})

    return {
        "condicao": pagina.condicao,
        "tratamento": pagina.tratamento,
        "ef_slug": solicitado or None,
        "ef_aplicado": None,
        "tipos_eficacia": list(tipos.values()),
        "evidencias": estudos,
        "url_detalhes": detalhes,
    }

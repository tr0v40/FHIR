"""Detalhes V2 para o cliente mobile. Nenhuma view web é executada."""

from itertools import chain
from re import fullmatch
from urllib.parse import urlencode

from django.db.models import Avg, Count, F, Prefetch
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse

from core.models import (
    Avaliacao, DetalhesTratamentoReacaoAdversa, EficaciaPorEvidencia,
    EvidenciasClinicas, PaginaDetalheTratamento,
)
from core.public_views_detalhes2 import _montar_eficacias_cards, _percentual_float
from core.public_views_listas2 import filtro_relacao_condicao


# Mesma ordem e rótulos da tabela de segurança de detalhes_tratamentos_v2.html.
POPULACOES = (
    ("criancas", "Crianças menores de 12 anos"),
    ("adolescentes", "Adolescentes 12 a 17 anos"),
    ("idosos", "Idosos +65 anos"),
    ("adultos", "Adultos"),
    ("lactantes", "Lactantes"),
    ("gravidez", "Gravidez"),
)


def _pagina_publicada(condicao_id, tratamento_id, *, carregar_detalhes=True):
    if not all(0 < pk <= 2**63 - 1 for pk in (condicao_id, tratamento_id)):
        raise Http404
    paginas = PaginaDetalheTratamento.objects.select_related("condicao", "tratamento")
    if carregar_detalhes:
        paginas = paginas.prefetch_related(
            "tratamento__tipo_tratamento",
            "tratamento__contraindicacoes",
            Prefetch(
                "tratamento__reacoes_adversas_detalhes",
                queryset=DetalhesTratamentoReacaoAdversa.objects.select_related("reacao_adversa"),
            ),
        )
    else:
        paginas = paginas.only("condicao__nome", "condicao__slug", "tratamento__nome", "tratamento__slug")
    pagina = get_object_or_404(
        paginas, publicada=True, condicao_id=condicao_id, tratamento_id=tratamento_id,
    )
    # Os dois slugs devem ser endereçáveis pela rota pública V2.
    for obj in (pagina.condicao, pagina.tratamento):
        if not fullmatch(r"[-a-zA-Z0-9_]+", obj.slug or ""):
            raise Http404
    return pagina


def _estudos(condicao, tratamento):
    estudos = list(
        EvidenciasClinicas.objects.filter(condicao_saude=condicao, tratamento=tratamento)
        .order_by(F("data_publicacao").desc(nulls_last=True), "-id")
        .prefetch_related(
            "paises",
            Prefetch(
                "eficacia_por_evidencias",
                queryset=EficaciaPorEvidencia.objects.select_related("tipo_eficacia"),
                to_attr="resultados",
            ),
        )
    )
    for estudo in estudos:
        estudo.resultados.sort(
            key=lambda e: _percentual_float(e.percentual_eficacia_calculado), reverse=True,
        )
    return estudos


def _avaliacoes(tratamento):
    # Somente os agregados públicos da view, sem carregar nomes ou comentários.
    dados = Avaliacao.objects.filter(tratamento=tratamento).aggregate(
        media=Avg("estrelas"), total=Count("id"),
    )
    media = dados["media"] or 0
    return {
        "total": dados["total"],
        "media": round(media, 1),
        "estrelas_preenchidas": max(0, min(5, int(round(media)))),
    }


def _prazo(tratamento):
    minimo, maximo = tratamento.prazo_efeito_min, tratamento.prazo_efeito_max
    if minimo is None and maximo is None:
        return None
    # A propriedade de faixa pressupõe dois limites e interpolaria "None".
    if minimo is None:
        texto = tratamento.prazo_efeito_max_formatado
    elif maximo is None:
        texto = tratamento.prazo_efeito_min_formatado
    else:
        texto = tratamento.prazo_efeito_faixa_formatada
    return {"min": minimo, "max": maximo, "unidade": tratamento.prazo_efeito_unidade, "texto": texto}


def get_treatment_detail(condicao_id, tratamento_id, ef=None):
    pagina = _pagina_publicada(condicao_id, tratamento_id)
    condicao, tratamento = pagina.condicao, pagina.tratamento
    relacao = (
        tratamento.condicoes_relacionadas.filter(aparecer_na_lista=True)
        .filter(filtro_relacao_condicao("condicao", condicao)).first()
    )
    estudos = _estudos(condicao, tratamento)
    cards = _montar_eficacias_cards(chain.from_iterable(e.resultados for e in estudos))

    # Na V2 ef é contexto de navegação. Um cartão conhecido sem dados é válido.
    solicitado = (ef or "").strip().lower()
    principal = next((c for c in cards if c["slug"] == solicitado), None)
    if principal is None:
        principal = next((c for c in cards if c["tem_dados"]), None)
    pesquisas = reverse("pesquisas_tratamento", kwargs={
        "condicao_slug": condicao.slug, "tratamento_slug": tratamento.slug,
    })
    if solicitado:
        pesquisas += "?" + urlencode({"ef": solicitado})

    return {
        "condicao": condicao,
        "tratamento": tratamento,
        "descricao": (relacao.descricao if relacao else "") or tratamento.descricao or "",
        "ef_solicitado": solicitado or None,
        "ef_slug": principal["slug"] if principal else None,
        "eficacia": {
            "explicacao": (
                "De acordo com as pesquisas, as taxas mínimas e máximas de pacientes "
                "que apresentaram benefícios após iniciar o tratamento foram:"
            ),
            "beneficios": cards,
        },
        "pesquisas": {"url": pesquisas, "limite_inicial": 5, "evidencias": estudos},
        "prazo": _prazo(tratamento),
        "seguranca": [
            {"grupo": chave, "nome": nome, "indicado": getattr(tratamento, f"indicado_{chave}"),
             "motivo": getattr(tratamento, f"motivo_{chave}") or None}
            for chave, nome in POPULACOES
        ],
        "reacoes_adversas": sorted(
            tratamento.reacoes_adversas_detalhes.all(),
            key=lambda r: _percentual_float(r.reacao_max), reverse=True,
        ),
        "avaliacoes": _avaliacoes(tratamento),
    }

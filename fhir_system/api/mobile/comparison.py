"""Comparação mobile restrita à condição e aos dois detalhes publicados."""

import re
import unicodedata
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Count, Max, Prefetch, Q, Sum
from django.http import Http404
from django.urls import reverse

from core import views_comparacoes as original
from core.models import (
    CondicaoSaude, Contraindicacao, DetalhesTratamentoReacaoAdversa, DetalhesTratamentoResumo,
    EficaciaPorEvidencia, EvidenciasClinicas, PaginaListaTratamento, TratamentoCondicao,
)
from core.public_views_listas2 import (
    classificar_tipo_eficacia_v2, filtro_relacao_condicao, get_grupos_fixos_eficacia_v2,
)


SLUG = re.compile(r"[-a-zA-Z0-9_]+")
IDENTIDADE = ("nome", "slug", "fabricante", "principio_ativo", "imagem")
GRAUS = ("MUITO_COMUM", "COMUM", "INCOMUM", "RARA", "MUITO_RARA", "NENHUMA")


def _condicao(pk):
    if not 0 < pk < 2**63:
        raise Http404
    c = CondicaoSaude.objects.filter(
        pk=pk, paginas_listas__publicada=True, paginas_listas__template=original.TEMPLATE_LISTA,
    ).only("nome", "slug", "condition").first()
    if not c or not SLUG.fullmatch(c.slug or ""):
        raise Http404
    return c


def _publicados(c):
    return DetalhesTratamentoResumo.objects.filter(
        paginas_publicas__condicao=c, paginas_publicas__publicada=True,
    ).distinct()


def _identidade(t, c):
    return {
        "tratamento_id": t.pk, "tratamento_slug": t.slug,
        "condicao_id": c.pk, "condicao_slug": c.slug,
        "nome": t.nome, "fabricante": (t.fabricante or "").strip(),
        "principio_ativo": original.obter_principio_ativo(t),
        "imagem": original.obter_imagem_tratamento(t) or None,
    }


def get_comparison_catalog(condicao_id):
    c = _condicao(condicao_id)
    items = [
        _identidade(t, c) for t in _publicados(c).only(*IDENTIDADE)
        if SLUG.fullmatch(t.slug or "")
    ]
    items.sort(key=lambda x: (x["nome"].casefold(), x["fabricante"].casefold(), x["tratamento_id"]))
    return {"condicao": c, "total": len(items), "tratamentos": items}


def _tipos_visiveis(c, ids):
    visiveis = set(TratamentoCondicao.objects.filter(
        filtro_relacao_condicao("condicao", c), tratamento_id__in=ids, aparecer_na_lista=True,
    ).values_list("tratamento_id", flat=True))
    paginas = PaginaListaTratamento.objects.filter(
        condicao_saude=c, publicada=True, template=original.TEMPLATE_LISTA,
    ).select_related("tipo_eficacia").prefetch_related(
        "tipos_eficacia",
        Prefetch("tratamentos_ocultos", queryset=DetalhesTratamentoResumo.objects.filter(
            pk__in=ids,
        ).only("pk")),
    )
    # União por tratamento: um tipo basta em uma página que não oculte esse tratamento.
    categorias = {}
    for pagina in paginas:
        permitidos = visiveis.difference(t.pk for t in pagina.tratamentos_ocultos.all())
        tipos = list(pagina.tipos_eficacia.all())
        if not tipos and pagina.tipo_eficacia_id:
            tipos = [pagina.tipo_eficacia]
        for tipo in tipos:
            grupo = classificar_tipo_eficacia_v2(tipo)
            if grupo:
                for pk in permitidos:
                    categorias[pk, tipo.pk] = original.categoria_segmento(grupo)
    return categorias


def _faixas(c, ids):
    categorias = _tipos_visiveis(c, ids)
    resultados = EficaciaPorEvidencia.objects.filter(
        evidencia__condicao_saude=c, evidencia__tratamento_id__in=ids,
        tipo_eficacia_id__in={tipo for _, tipo in categorias},
    ).select_related("evidencia").only(
        "evidencia__tratamento_id", "tipo_eficacia_id",
        "participantes_com_beneficio", "participantes_iniciaram_tratamento",
    )
    faixas = {}
    for item in resultados.iterator():
        pk = item.evidencia.tratamento_id
        categoria = categorias.get((pk, item.tipo_eficacia_id))
        if categoria:
            valor = item.percentual_eficacia_calculado
            baixo, alto = faixas.get((pk, categoria), (valor, valor))
            faixas[pk, categoria] = min(baixo, valor), max(alto, valor)
    return faixas


def _percentual(valor, fixo=False):
    if valor is None:
        return None
    numero = Decimal(str(valor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    texto = f"{numero:,.2f}" if fixo else f"{numero:,.2f}".rstrip("0").rstrip(".")
    return texto.translate(str.maketrans(".,", ",.")) + "%"


def _eficacia(pk, faixas):
    items = []
    for grupo in get_grupos_fixos_eficacia_v2().values():
        categoria = original.categoria_segmento(grupo)
        baixo, alto = faixas.get((pk, categoria), (None, None))
        items.append({
            "id": categoria, "nome": grupo["nome"], "ordem": grupo["ordem"],
            "disponivel": baixo is not None, "min": baixo, "max": alto,
            "min_str": _percentual(baixo, True), "max_str": _percentual(alto, True),
            "fora_da_faixa": baixo is not None and (baixo < 0 or alto > 100),
        })
    return sorted(items, key=lambda x: x["ordem"])


def _resumos(c, ids):
    # Sem joins com eficácias: uma linha por artigo, mesmo com vários desfechos.
    rows = EvidenciasClinicas.objects.filter(
        condicao_saude=c, tratamento_id__in=ids,
    ).order_by().values("tratamento_id").annotate(
        quantidade_artigos=Count("pk"),
        quantidade_participantes=Sum("numero_participantes", filter=Q(numero_participantes__gte=0)),
        rigor_maximo=Max("rigor_da_pesquisa", filter=Q(rigor_da_pesquisa__range=(1, 7))),
    )
    return {row["tratamento_id"]: row for row in rows}


def _indicacao(valor):
    if valor in (True, False):
        return bool(valor)
    texto = str(valor).strip().lower()
    if texto in ("sim", "true", "1"):
        return True
    if texto in ("não", "nao", "false", "0"):
        return False
    return None


def _normalizar(nome):
    return re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", nome.strip())).lower()


def _uniao_restricoes(primeiro, segundo):
    a, b = ({_normalizar(n): n for n in t["contraindicacoes"]} for t in (primeiro, segundo))
    return [
        {"nome": nome, "registrada_1": chave in a, "registrada_2": chave in b}
        for chave, nome in sorted({**a, **b}.items())
    ]


def _frequencia(registro):
    a, b = registro.reacao_min, registro.reacao_max
    valores = [v for v in (a, b) if v is not None]
    return {
        "min": a, "max": b,
        "texto": " a ".join(_percentual(v) for v in dict.fromkeys(valores)) or None,
    }


def _reacoes(ids):
    registros = DetalhesTratamentoReacaoAdversa.objects.filter(
        tratamento_id__in=ids,
    ).select_related("reacao_adversa").only(
        "tratamento_id", "grau_comunalidade", "reacao_min", "reacao_max", "reacao_adversa__nome",
    ).order_by("pk")
    grupos = defaultdict(dict)
    for r in registros:
        grau = (r.grau_comunalidade or "").upper()
        if grau not in GRAUS:
            continue
        nome = str(r.reacao_adversa)
        chave = r.reacao_adversa_id or nome.strip().lower()
        linha = grupos[grau].setdefault(chave, {
            "reacao_id": r.reacao_adversa_id, "nome": nome,
            "tratamento_1": None, "tratamento_2": None,
        })
        coluna = "tratamento_1" if r.tratamento_id == ids[0] else "tratamento_2"
        linha[coluna] = _frequencia(r)
    return [
        {"grau": grau, "reacoes": sorted(grupos[grau].values(), key=lambda x: x["nome"].casefold())}
        for grau in GRAUS
    ]


def _coluna(t, c, faixas, resumos):
    kwargs = {"condicao_id": c.pk, "tratamento_id": t.pk}
    valores = original.obter_valores_tratamento(t)
    nomes = {str(item).strip() for item in t.contraindicacoes.all()}
    return {
        **_identidade(t, c),
        "url_detalhes": reverse("mobile-treatment-detail", kwargs=kwargs),
        "url_pesquisas": reverse("mobile-treatment-research", kwargs=kwargs),
        "prazo": {
            "min": t.prazo_efeito_min, "max": t.prazo_efeito_max,
            "unidade": t.prazo_efeito_unidade or None, "texto": original.obter_prazo_efeito(t),
        },
        "eficacia": _eficacia(t.pk, faixas),
        "evidencias": resumos.get(t.pk, {
            "quantidade_artigos": 0, "quantidade_participantes": None, "rigor_maximo": None,
        }),
        "seguranca": {k: _indicacao(v) for k, v in original.obter_seguranca(t).items()},
        "contraindicacoes": sorted(nomes - {""}, key=lambda n: (n.casefold(), n)),
        "custo": {
            "valor_brl": t.custo_medicamento, "formatado": valores["preco"],
            "especificacao": valores["especificacao"],
        },
    }


def get_comparison(condicao_id, tratamento_1, tratamento_2):
    c = _condicao(condicao_id)
    ids = (tratamento_1, tratamento_2)
    tratamentos = _publicados(c).filter(pk__in=ids).only(
        *IDENTIDADE, "prazo_efeito_min", "prazo_efeito_max", "prazo_efeito_unidade",
        "custo_medicamento", "especificacao_do_custo", "indicado_criancas",
        "indicado_adolescentes", "indicado_idosos", "indicado_adultos",
        "indicado_lactantes", "indicado_gravidez",
    ).prefetch_related(Prefetch("contraindicacoes", queryset=Contraindicacao.objects.only("nome")))
    por_id = {t.pk: t for t in tratamentos if SLUG.fullmatch(t.slug or "")}
    if len(por_id) != 2:
        raise Http404
    faixas = _faixas(c, ids)
    resumos = _resumos(c, ids)
    colunas = [_coluna(por_id[pk], c, faixas, resumos) for pk in ids]
    return {
        "condicao": c, "tratamentos": colunas,
        "contraindicacoes": _uniao_restricoes(*colunas), "reacoes_adversas": _reacoes(ids),
    }

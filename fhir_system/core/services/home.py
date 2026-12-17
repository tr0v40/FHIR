
from collections import defaultdict

from django.db.models import Exists, OuterRef
from django.urls import reverse, NoReverseMatch

from core.models import (
    EficaciaPorEvidencia,
    PaginaListaTratamento,
    PaginaDetalheTratamento,
)

from core.public_views_listas2 import (
    classificar_tipo_eficacia_v2,
)


def _beneficios_por_par(paginas):
    publicadas = paginas.filter(
        tratamento_id=OuterRef("evidencia__tratamento_id"),
        condicao_id=OuterRef("evidencia__condicao_saude_id"),
    )
    eficacias = (
        EficaciaPorEvidencia.objects.filter(Exists(publicadas))
        .select_related("evidencia", "tipo_eficacia")
        .only(
            "evidencia__tratamento_id", "evidencia__condicao_saude_id",
            "tipo_eficacia__tipo_eficacia", "tipo_eficacia__slug",
        )
    )
    beneficios = defaultdict(set)
    for eficacia in eficacias.iterator():
        categoria = classificar_tipo_eficacia_v2(eficacia.tipo_eficacia)
        if categoria:
            evidencia = eficacia.evidencia
            chave = (evidencia.tratamento_id, evidencia.condicao_saude_id)
            beneficios[chave].add(categoria["slug"])
    return beneficios


def _primeiro_beneficio(tratamento, condicao):
    # Sem ordem explícita, o lote pode devolver outro primeiro benefício.
    # Preserve a consulta original para pares com mais de uma categoria.
    evidencias = (
        tratamento.evidencias.filter(condicao_saude=condicao)
        .prefetch_related("eficacia_por_evidencias__tipo_eficacia")
        .distinct()
    )
    for evidencia in evidencias:
        for eficacia in evidencia.eficacia_por_evidencias.all():
            categoria = classificar_tipo_eficacia_v2(eficacia.tipo_eficacia)
            if categoria:
                return categoria["slug"]
    return ""


def get_home_data():

    # =========================================================
    # DOENÇAS / CONDIÇÕES DE SAÚDE
    # =========================================================

    paginas_lista = (
        PaginaListaTratamento.objects
        .filter(
            publicada=True,
            condicao_saude__isnull=False,
            template="core/lista_tratamentos_v2.html",
        )
        .select_related(
            "condicao_saude"
        )
        .order_by(
            "condicao_saude__nome"
        )
    )


    condicoes_home = []
    condicoes_adicionadas = set()


    for pagina in paginas_lista:

        condicao = pagina.condicao_saude

        if not condicao:
            continue

        if not condicao.slug:
            continue

        if condicao.pk in condicoes_adicionadas:
            continue


        condicoes_adicionadas.add(
            condicao.pk
        )


        condicoes_home.append({
            "id": condicao.pk,
            "slug": condicao.slug,

            "nome":
                condicao.nome,

            "url":
                reverse(
                    "pagina_lista_v2",
                    kwargs={
                        "condicao_slug":
                            condicao.slug,
                    },
                ),

        })


    # =========================================================
    # TRATAMENTOS
    # =========================================================

    paginas_tratamentos = (
        PaginaDetalheTratamento.objects
        .filter(
            publicada=True,
            tratamento__isnull=False,
            condicao__isnull=False,
        )
        .select_related(
            "tratamento",
            "condicao",
        )
        .order_by(
            "tratamento__nome",
            "tratamento__fabricante",
            "condicao__nome",
        )
    )


    tratamentos_home = []

    tratamentos_adicionados = set()
    beneficios = _beneficios_por_par(paginas_tratamentos) if paginas_tratamentos else {}


    for pagina in paginas_tratamentos:

        tratamento = pagina.tratamento
        condicao = pagina.condicao


        if not tratamento:
            continue

        if not condicao:
            continue

        if not tratamento.slug:
            continue

        if not condicao.slug:
            continue


        # =====================================================
        # EVITA DUPLICIDADE
        # =====================================================

        chave = (
            tratamento.pk,
            condicao.pk,
        )


        if chave in tratamentos_adicionados:
            continue


        # =====================================================
        # DESCOBRE UM BENEFÍCIO V2 VÁLIDO
        # =====================================================

        slugs = beneficios.get(chave)
        if not slugs:
            continue
        if len(slugs) == 1:
            ef_slug = next(iter(slugs))
        else:
            ef_slug = _primeiro_beneficio(tratamento, condicao)


        # =====================================================
        # IMPORTANTE
        #
        # A página de detalhe V2 exige um benefício válido.
        # Se não existir benefício V2 para esse tratamento +
        # condição, não colocamos a opção no dropdown.
        # =====================================================

        if not ef_slug:
            continue


        tratamentos_adicionados.add(
            chave
        )


        # =====================================================
        # URL DA PÁGINA DE DETALHES
        # =====================================================

        url_base_detalhe = reverse(
            "pagina_detalhe_tratamento_v2",
            kwargs={
                "condicao_slug":
                    condicao.slug,

                "tratamento_slug":
                    tratamento.slug,
            },
        )


        url_detalhe = (
            f"{url_base_detalhe}"
            f"?ef={ef_slug}"
        )


        # =====================================================
        # URL DOS ARTIGOS / PESQUISAS
        # =====================================================

        try:

            url_base_pesquisas = reverse(
                "pesquisas_tratamento",
                kwargs={
                    "condicao_slug":
                        condicao.slug,

                    "tratamento_slug":
                        tratamento.slug,
                },
            )


            url_pesquisas = (
                f"{url_base_pesquisas}"
                f"?ef={ef_slug}"
            )


        except NoReverseMatch:

            url_pesquisas = ""


        # =====================================================
        # FABRICANTE
        # =====================================================

        fabricante = (
            tratamento.fabricante
            or ""
        ).strip()


        # =====================================================
        # LABEL
        #
        # Cefaly — CEFALY Technology
        # =====================================================

        if fabricante:

            label = (
                f"{tratamento.nome}"
                f" — "
                f"{fabricante}"
            )

        else:

            label = tratamento.nome


        # =====================================================
        # ITEM
        # =====================================================

        tratamentos_home.append({
            "tratamento_id": tratamento.pk,
            "tratamento_slug": tratamento.slug,
            "condicao_id": condicao.pk,
            "condicao_slug": condicao.slug,

            "nome":
                tratamento.nome,

            "fabricante":
                fabricante,

            "condicao":
                condicao.nome,

            "label":
                label,

            "ef_slug":
                ef_slug,

            "url":
                url_detalhe,

            "url_pesquisas":
                url_pesquisas,

        })


    # =========================================================
    # CONTEXTO
    # =========================================================

    context = {

        "condicoes_home":
            condicoes_home,

        "tratamentos_home":
            tratamentos_home,

    }


    # =========================================================
    # TEMPLATE
    # =========================================================


    context = {
        "condicoes_home": condicoes_home,
        "tratamentos_home": tratamentos_home,
    }

    return context

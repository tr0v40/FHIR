from functools import partial
from unittest.mock import patch

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import path, reverse

from core.models import (
    CondicaoSaude, Contraindicacao, DetalhesTratamentoReacaoAdversa,
    DetalhesTratamentoResumo, EficaciaPorEvidencia, EvidenciasClinicas,
    PaginaDetalheTratamento, PaginaListaTratamento, ReacaoAdversa,
    TipoEficacia, TipoTratamento, TratamentoCondicao,
)
from core.public_views_listas2 import montar_segmentos_lista_v2
from core.public_views_listas4 import (
    complementar_indicadores_v4, montar_listas_v4, preparar_paginacao_v4,
)
from mobile_accounts.local_tests.scope import validate_django

from . import treatments
from .tests import BASE, MobileSessionTestCase
from .treatment_serializers import TreatmentListSerializer


# Apenas para reverse(). O cliente continua usando o URLconf real do laboratório.
urlpatterns = [
    path("tratamentos-v2/<slug:condicao_slug>/<slug:tratamento_slug>/",
         treatments.get_treatments, name="pagina_detalhe_tratamento_v2"),
    path("tratamentos/<slug:condicao_slug>/com-filtros/",
         treatments.get_treatments, name="tratamentos_dinamicos_unificados"),
]

BOM = "Redução dos sintomas"
OTIMO = "Eliminação dos sintomas"


@patch.object(treatments, "reverse", partial(reverse, urlconf=__name__))
class TreatmentListTests(MobileSessionTestCase):
    def setUp(self):
        super().setUp()
        validate_django()
        self.c = CondicaoSaude.objects.create(nome="Alfa")
        self.page = PaginaListaTratamento.objects.create(
            condicao_saude=self.c, template="core/lista_tratamentos_v2.html",
        )
        self.path = f"conditions/{self.c.pk}/treatments/"

    def treatment(self, nome="Produto", *, visible=True, published=True, **fields):
        t = DetalhesTratamentoResumo.objects.create(nome=nome, **fields)
        TratamentoCondicao.objects.create(
            tratamento=t, condicao=self.c, aparecer_na_lista=visible,
        )
        PaginaDetalheTratamento.objects.create(
            tratamento=t, condicao=self.c, publicada=published, meta_title="interno",
        )
        return t

    def evidence(self, t, tipo=BOM, hits=6, *, started=10, n=10, rigor=3,
                 condition=None, configured=True):
        kind, _ = TipoEficacia.objects.get_or_create(tipo_eficacia=tipo)
        if configured:
            self.page.tipos_eficacia.add(kind)
        ev = EvidenciasClinicas.objects.create(
            tratamento=t, condicao_saude=condition or self.c, numero_participantes=n,
            rigor_da_pesquisa=rigor, descricao="interno",
        )
        EficaciaPorEvidencia.objects.create(
            evidencia=ev, tipo_eficacia=kind, participantes_com_beneficio=hits,
            participantes_iniciaram_tratamento=started,
        )
        return kind

    def data(self):
        response = self.request_session(self.issue(), self.path)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        body = response.json()
        data = body.pop("data")
        self.assertEqual(body, {
            "application": "Telix Mobile", "api_version": "v1", "status": "success",
        })
        self.assertNotIn("interno", str(data))
        return data

    def test_session_required_and_revoked(self):
        self.assert_error(self.client.get(BASE + self.path), 401, "invalid_session")
        token = self.issue()
        self.assertEqual(self.request_session(token, "auth/logout/").status_code, 200)
        self.assert_error(self.request_session(token, self.path), 401, "invalid_session")

    def test_access_denied(self):
        token = self.issue()
        self.user.groups.remove(self.group)
        self.assert_error(self.request_session(token, self.path), 403, "access_denied")

    def test_read_only_and_maintenance(self):
        token = self.issue()
        response = self.client.post(BASE + self.path, HTTP_AUTHORIZATION=f"Token {token}")
        self.assert_error(response, 405, "method_not_allowed")
        self.config.maintenance_mode = True
        self.config.save()
        self.assert_error(self.request_session(token, self.path), 503, "maintenance")

    def test_missing_unpublished_wrong_template_and_invalid_slug(self):
        token = self.issue()
        missing = CondicaoSaude.objects.create(nome="Ausente")
        pk = missing.pk
        missing.delete()
        self.assert_error(self.request_session(token, f"conditions/{pk}/treatments/"), 404, "not_found")
        for attrs in ({"publicada": False}, {"publicada": True, "template": "outro.html"}):
            PaginaListaTratamento.objects.filter(pk=self.page.pk).update(**attrs)
            self.assert_error(self.request_session(token, self.path), 404, "not_found")
        self.page.save()
        CondicaoSaude.objects.filter(pk=self.c.pk).update(slug=None)
        self.assert_error(self.request_session(token, self.path), 404, "not_found")

    def test_empty_published_page(self):
        data = self.data()
        self.assertEqual(data["condicao"], {"id": self.c.pk, "slug": "alfa", "nome": "Alfa"})
        self.assertEqual(data["grupos"], [])
        self.assertEqual(data["total"], 0)
        self.assertEqual(data["limite_inicial"], 50)

    def test_exclusions_and_condition_scope(self):
        other = CondicaoSaude.objects.create(nome="Outra")
        hidden = self.treatment("Oculto")
        self.page.tratamentos_ocultos.add(hidden)
        missing = self.treatment("Sem relação")
        missing.condicoes_relacionadas.all().delete()
        TratamentoCondicao.objects.create(tratamento=missing, condicao=other)
        for t in (hidden, missing, self.treatment("Privado", published=False),
                  self.treatment("Invisível", visible=False)):
            self.evidence(t)
        self.evidence(self.treatment("Outra"), condition=other)
        self.evidence(self.treatment("Não configurado"), OTIMO, configured=False)
        for tipo in ("Cura", "Prevenção", "Outro"):
            self.evidence(self.treatment(tipo), tipo)
        valid = self.treatment("Válido")
        self.evidence(valid)
        group, = self.data()["grupos"]
        self.assertEqual([i["tratamento_id"] for i in group["tratamentos"]], [valid.pk])

    def test_groups_ranges_and_navigation(self):
        t = self.treatment()
        for tipo, hits in [(BOM, 8), (BOM, 2), (OTIMO, 5), ("Controle", 7), ("Remissão", 4)]:
            self.evidence(t, tipo, hits)
        data = self.data()
        self.assertEqual(data["total"], 2)
        crise, melhora = data["grupos"]
        self.assertEqual([crise["slug"], melhora["slug"]], ["crise", "melhora-duradoura"])
        first, second = [g["tratamentos"][0] for g in (crise, melhora)]
        self.assertEqual(first["bom"], {
            "beneficio_slug": "reducao-temporaria-dos-sintomas",
            "min": 20, "max": 80, "min_str": "20,00", "max_str": "80,00",
        })
        self.assertEqual(first["otimo"]["max"], 50)
        self.assertEqual(second["bom"]["min"], 70)
        self.assertEqual(second["otimo"]["max"], 40)
        self.assertEqual(second["ef_slug"], "reducao-persistente-dos-sintomas")
        self.assertEqual([first["posicao"], second["posicao"]], [1, 2])
        self.assertEqual(first["url"], "/tratamentos-v2/alfa/produto/?ef=reducao-temporaria-dos-sintomas")
        self.assertEqual(data["url_filtros"], "/tratamentos/alfa/com-filtros/")
        self.assertEqual(crise["acoes"][1]["url"],
                         "/tratamentos/alfa/com-filtros/?grupo=crise&filtro=contraindicacao")
        self.assertEqual([a["valor"] for a in melhora["acoes"]], ["custo", "prazo", "risco", "seguranca"])

    def test_order_by_bom_then_otimo(self):
        for nome, bom, otimo in [("A", 5, 3), ("B", None, 10), ("C", 5, 6), ("D", 7, None)]:
            t = self.treatment(nome)
            if bom is not None:
                self.evidence(t, BOM, bom)
            if otimo is not None:
                self.evidence(t, OTIMO, otimo)
        cards = self.data()["grupos"][0]["tratamentos"]
        self.assertEqual([i["nome"] for i in cards], ["D", "C", "A", "B"])
        self.assertIsNone(cards[-1]["bom"])
        self.assertEqual(cards[-1]["ef_slug"], "eliminacao-temporaria-dos-sintomas")

    def test_indicators_safety_and_public_fields(self):
        t = self.treatment(fabricante="F", principio_ativo="P", descricao="Geral", comentario="interno")
        t.condicoes_relacionadas.update(descricao="Específica")
        t.tipo_tratamento.add(TipoTratamento.objects.create(nome="Teste"))
        self.evidence(t, n=12, rigor=4)
        self.evidence(t, "Cura", n=8, rigor=6)
        self.evidence(t, n=-1, rigor=8)
        self.evidence(t, n=80, rigor=7, condition=CondicaoSaude.objects.create(nome="Beta"))
        for nome in ("A", "B"):
            t.contraindicacoes.add(Contraindicacao.objects.create(nome=nome))
        for risco in ("1.25", "8.50", "3.75"):
            DetalhesTratamentoReacaoAdversa.objects.create(
                tratamento=t, reacao_adversa=ReacaoAdversa.objects.create(nome=risco),
                reacao_max=risco,
            )
        card, = self.data()["grupos"][0]["tratamentos"]
        self.assertEqual((card["participantes"], card["rigor"]), (20, 6))
        self.assertEqual((card["contraindicacoes"], card["reacoes_adversas"]), (2, 3))
        self.assertEqual(card["risco_percentual"], "8.50")
        self.assertEqual(card["descricao"], "Específica")
        self.assertEqual((card["tipos"], card["fabricante"], card["principio_ativo"]), (["Teste"], "F", "P"))
        self.assertEqual((card["condicao_id"], card["tratamento_id"]), (self.c.pk, t.pk))
        self.assertEqual(set(card), {
            "tratamento_id", "tratamento_slug", "condicao_id", "condicao_slug", "nome",
            "fabricante", "tipos", "imagem", "principio_ativo", "descricao", "bom", "otimo",
            "participantes", "rigor", "contraindicacoes", "reacoes_adversas", "risco_percentual",
            "custo_brl", "prazo", "posicao", "visivel_inicial", "ef_slug", "url",
        })

    def test_absent_values_and_legacy_type(self):
        t = self.treatment(descricao="Geral")
        self.page.tipo_eficacia = self.evidence(t, n=-1, rigor=0, started=0, configured=False)
        self.page.save()
        card, = self.data()["grupos"][0]["tratamentos"]
        for key in ("prazo", "custo_brl", "otimo", "rigor", "risco_percentual", "participantes", "imagem"):
            self.assertIsNone(card[key])
        self.assertEqual(card["bom"]["min"], 0)  # Regra explícita do model.
        self.assertEqual(card["descricao"], "Geral")

    def test_cost_and_treatment_time(self):
        for nome, minimo, maximo in [("A", 1, 3), ("B", None, 2), ("C", 1, 1), ("D", 2, None)]:
            t = self.treatment(nome, prazo_efeito_min=minimo, prazo_efeito_max=maximo,
                               prazo_efeito_unidade="dia", custo_medicamento="12.30")
            t.condicoes_relacionadas.update(prazo_efeito_min=90)
            self.evidence(t)
        cards = self.data()["grupos"][0]["tratamentos"]
        self.assertEqual({i["nome"]: i["prazo"]["texto"] for i in cards},
                         {"A": "1 dia a 3 dias", "B": "2 dias", "C": "1 dia", "D": "2 dias"})
        self.assertEqual(cards[0]["custo_brl"], "12.30")

    def test_global_limit_spans_groups(self):
        for index in range(50):
            t = self.treatment(f"Exemplo {index}")
            self.evidence(t)
        self.evidence(t, "Controle")
        data = self.data()
        self.assertEqual(data["total"], 51)
        crise, melhora = data["grupos"]
        self.assertTrue(crise["tratamentos"][-1]["visivel_inicial"])
        last, = melhora["tratamentos"]
        self.assertEqual(last["posicao"], 51)
        self.assertFalse(last["visivel_inicial"])

    def test_equivalence_and_query_overhead(self):
        for size in (1, 4):
            for i in range(size - DetalhesTratamentoResumo.objects.count()):
                self.evidence(self.treatment(f"Produto {size}-{i}"), hits=i + size)
            with CaptureQueriesContext(connection) as original:
                page = PaginaListaTratamento.objects.select_related(
                    "condicao_saude", "tipo_eficacia",
                ).get(pk=self.page.pk)
                groups = montar_listas_v4(montar_segmentos_lista_v2(page, page.condicao_saude))
                complementar_indicadores_v4(groups, page.condicao_saude)
                preparar_paginacao_v4(groups)
            # Uma agregação adicional para as duas contagens de segurança.
            with self.assertNumQueries(len(original) + 1):
                result = treatments.get_treatments(self.c.pk)
            with self.assertNumQueries(0):
                cards = TreatmentListSerializer(result).data["grupos"][0]["tratamentos"]
            self.assertEqual(len(cards), size)
            self.assertEqual(
                [(c["tratamento_id"], c["bom"]["max"], c["participantes"]) for c in cards],
                [(i["tratamento_id"], i["bom"]["max"], i["participantes_v4"]) for i in groups[0]["itens"]],
            )

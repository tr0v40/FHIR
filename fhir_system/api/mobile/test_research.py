from datetime import date
from functools import partial
from unittest.mock import patch
from urllib.parse import urlencode

from django.urls import path, reverse

from core.models import (
    Avaliacao, CondicaoSaude, DetalhesTratamentoResumo, EficaciaPorEvidencia,
    EvidenciasClinicas, PaginaDetalheTratamento, PaginaListaTratamento, Pais,
    TipoEficacia, TratamentoCondicao,
)
from core.services import home
from mobile_accounts.local_tests.scope import validate_django

from . import research, treatment_detail, treatments
from .research_serializers import TreatmentResearchSerializer
from .tests import BASE, MobileSessionTestCase


# Apenas para reverse dos caminhos web legados no teste entre telas.
urlpatterns = [
    path("<slug:condicao_slug>/", home.get_home_data, name="pagina_lista_v2"),
    path("tratamentos-v2/<slug:condicao_slug>/<slug:tratamento_slug>/",
         home.get_home_data, name="pagina_detalhe_tratamento_v2"),
    path("pesquisas-e-artigos-sobre-tratamentos/<slug:condicao_slug>/<slug:tratamento_slug>",
         home.get_home_data, name="pesquisas_tratamento"),
    path("tratamentos/<slug:condicao_slug>/com-filtros/",
         home.get_home_data, name="tratamentos_dinamicos_unificados"),
]


class ResearchTests(MobileSessionTestCase):
    def setUp(self):
        super().setUp()
        validate_django()
        self.c = CondicaoSaude.objects.create(nome="Alfa")
        self.t = DetalhesTratamentoResumo.objects.create(
            nome="Exemplo", slug="produto-x", comentario="interno",
        )
        self.page = PaginaDetalheTratamento.objects.create(
            condicao=self.c, tratamento=self.t, meta_description="interno",
        )
        self.detail = f"conditions/{self.c.pk}/treatments/{self.t.pk}/"
        self.path = self.detail + "research/"

    def study(self, **fields):
        fields.setdefault("tratamento", self.t)
        fields.setdefault("condicao_saude", self.c)
        fields.setdefault("numero_participantes", 40)
        fields.setdefault("descricao", "Texto")
        return EvidenciasClinicas.objects.create(**fields)

    def result(self, study, name, hits, started):
        tipo, _ = TipoEficacia.objects.get_or_create(tipo_eficacia=name)
        EficaciaPorEvidencia.objects.create(
            evidencia=study, tipo_eficacia=tipo, participantes_com_beneficio=hits,
            participantes_iniciaram_tratamento=started,
        )
        return tipo

    def data(self, query=""):
        if not hasattr(self, "session_token"):
            self.session_token = self.issue()
        response = self.request_session(self.session_token, self.path + query)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        body = response.json()
        data = body.pop("data")
        self.assertEqual(body, {
            "application": "Telix Mobile", "api_version": "v1", "status": "success",
        })
        self.assertNotIn("interno", str(data))
        return data

    def test_missing_and_revoked_session(self):
        self.assert_error(self.client.get(BASE + self.path), 401, "invalid_session")
        token = self.issue()
        self.assertEqual(self.request_session(token, "auth/logout/").status_code, 200)
        self.assert_error(self.request_session(token, self.path), 401, "invalid_session")

    @patch("api.mobile.views.get_research")
    def test_maintenance_and_denied_before_data(self, service):
        token = self.issue()
        self.config.maintenance_mode = True
        self.config.save()
        self.assert_error(self.request_session(token, self.path), 503, "maintenance")
        self.config.maintenance_mode = False
        self.config.save()
        self.user.groups.remove(self.group)
        self.assert_error(self.request_session(token, self.path), 403, "access_denied")
        service.assert_not_called()

    def test_read_only(self):
        token = self.issue()
        for method in (self.client.post, self.client.delete, self.client.patch, self.client.put):
            response = method(BASE + self.path, HTTP_AUTHORIZATION=f"Token {token}")
            self.assert_error(response, 405, "method_not_allowed")

    def test_missing_wrong_or_unpublished_pair(self):
        token = self.issue()
        c = CondicaoSaude.objects.create(nome="Beta")
        t = DetalhesTratamentoResumo.objects.create(nome="Outro")
        PaginaDetalheTratamento.objects.create(condicao=c, tratamento=t)
        self.study(condicao_saude=c)
        for cid, tid in ((c.pk, self.t.pk), (self.c.pk, t.pk), (c.pk + 1, self.t.pk),
                         (self.c.pk, t.pk + 1), (2**63, self.t.pk)):
            route = f"conditions/{cid}/treatments/{tid}/research/"
            self.assert_error(self.request_session(token, route), 404, "not_found")
        self.study()
        self.page.publicada = False
        self.page.save()
        self.assert_error(self.request_session(token, self.path), 404, "not_found")
        self.page.publicada = True
        self.page.save()
        CondicaoSaude.objects.filter(pk=self.c.pk).update(slug=None)
        self.assert_error(self.request_session(token, self.path), 404, "not_found")

    def test_published_empty_without_list(self):
        data = self.data()
        self.assertEqual(data, {
            "condicao_id": self.c.pk, "condicao_slug": "alfa", "condicao_nome": "Alfa",
            "tratamento_id": self.t.pk, "tratamento_slug": "produto-x", "nome": "Exemplo",
            "ef_slug": None, "ef_aplicado": None, "tipos_eficacia": [], "evidencias": [],
            "url_detalhes": BASE + self.detail,
        })

    def test_exact_pair_including_study_without_results(self):
        other = CondicaoSaude.objects.create(nome="Outra")
        product = DetalhesTratamentoResumo.objects.create(nome="Outro")
        self.result(self.study(condicao_saude=other), "Cura", 1, 1)
        self.result(self.study(tratamento=product), "Controle", 2, 3)
        self.study(condicao_saude=None)
        own = self.study(numero_participantes=0, rigor_da_pesquisa=0)
        data = self.data("?ef=cura")
        self.assertEqual(data["tipos_eficacia"], [])
        row, = data["evidencias"]
        self.assertEqual(row, {
            "id": own.pk, "participantes": 0, "rigor": 0, "imagem": None,
            "publicacao": None, "paises": [], "referencia": None, "link": None,
            "autores": None, "resumo": "Texto", "resultados": [],
        })

    def test_ef_only_affects_return_context(self):
        self.result(self.study(), "Controle", 2, 4)
        self.result(self.study(), "Prevenção", 1, 3)
        original = self.data()
        for ef in (" Reducao-Persistente-Dos-Sintomas ", "cura", "invalido", " ", "x&outro=1"):
            with self.subTest(ef=ef):
                data = self.data("?ef=antigo&" + urlencode({"ef": ef}))
                normalized = ef.strip().lower()
                self.assertEqual(data["ef_slug"], normalized or None)
                self.assertIsNone(data["ef_aplicado"])
                self.assertEqual(data["evidencias"], original["evidencias"])
                self.assertEqual(data["tipos_eficacia"], original["tipos_eficacia"])
                suffix = "?" + urlencode({"ef": normalized}) if normalized else ""
                self.assertEqual(data["url_detalhes"], BASE + self.detail + suffix)

    def test_full_date_then_id_no_pagination(self):
        missing = self.study()
        older = self.study(data_publicacao=date(2020, 1, 1))
        first = self.study(data_publicacao=date(2023, 2, 20))
        second = self.study(data_publicacao=date(2023, 2, 20))
        third = self.study(data_publicacao=date(2023, 2, 1))
        last_missing = self.study()
        self.result(older, "Cura", 10, 10)
        rows = self.data()["evidencias"]
        self.assertEqual([r["id"] for r in rows], [
            second.pk, first.pk, third.pk, older.pk, last_missing.pk, missing.pk,
        ])
        self.assertEqual(rows[0]["publicacao"], "02/2023")
        self.assertIsNone(rows[-1]["publicacao"])

    def test_result_order_denominators_and_categories(self):
        study = self.study(numero_participantes=150, participantes_com_beneficio=99,
                           participantes_iniciaram_tratamento=100)
        control = self.result(study, "Controle", 1, 3)
        prevention = self.result(study, "Prevenção", 7, 8)
        self.result(study, "Cura", 0, 0)
        self.result(study, "Outro", 1, 5)
        self.result(self.study(), "Controle", 1, 2)
        data = self.data()
        self.assertEqual(len(data["tipos_eficacia"]), 4)
        self.assertIn({"id": control.pk, "slug": "controle", "nome": "Controle"},
                      data["tipos_eficacia"])
        row = next(e for e in data["evidencias"] if e["id"] == study.pk)
        self.assertEqual(row["participantes"], 150)
        results = row["resultados"]
        self.assertEqual([r["tipo"] for r in results], ["Prevenção", "Controle", "Outro", "Cura"])
        self.assertEqual(results[0], {
            "tipo": "Prevenção", "tipo_id": prevention.pk, "percentual": 87.5,
            "participantes_com_beneficio": 7, "participantes_iniciaram_tratamento": 8,
        })
        self.assertAlmostEqual(results[1]["percentual"], 100 / 3)
        self.assertEqual([r["percentual"] for r in results[2:]], [20, 0])
        self.assertEqual(results[-1]["participantes_iniciaram_tratamento"], 0)

    def test_public_bibliography_rigor_and_privacy(self):
        Avaliacao.objects.create(tratamento=self.t, usuario_nome="interno", comentario="interno")
        study = self.study(
            titulo="interno", evidence_title="interno", autores="Equipe Alfa",
            referencia_bibliografica="Artigo fictício", rigor_da_pesquisa=6,
            descricao="Linha 1\nLinha 2", fonte="interno", link_pdf_estudo="https://example.invalid/interno",
            imagem_estudo="evidencias/exemplo.png",
        )
        for country in ("Brazil", "Chile", "Portugal", "Argentina"):
            study.paises.add(Pais.objects.create(nome=country))
        row, = self.data()["evidencias"]
        self.assertEqual(row["autores"], "Equipe Alfa")
        self.assertEqual(row["referencia"], "Artigo fictício")
        self.assertEqual(row["rigor"], 6)
        self.assertEqual(row["resumo"], "Linha 1\nLinha 2")
        self.assertTrue(row["imagem"].endswith("evidencias/exemplo.png"))
        self.assertCountEqual(row["paises"], ["Brasil", "Chile", "Portugal", "Argentina"])
        self.assertNotIn("titulo", row)

    def test_external_links_and_empty_strings(self):
        valid = "https://example.invalid/artigo?x=1"
        links = (valid, "javascript:void(0)", "file:///artigo", "//example.invalid",
                 "https://user@example.invalid", "https://[", "https://bad host", "")
        studies = [self.study(link_estudo=url, autores="", referencia_bibliografica="") for url in links]
        rows = {r["id"]: r for r in self.data()["evidencias"]}
        self.assertEqual(rows[studies[0].pk]["link"], valid)
        for study in studies[1:]:
            self.assertIsNone(rows[study.pk]["link"])
            self.assertEqual(rows[study.pk]["autores"], "")
            self.assertEqual(rows[study.pk]["referencia"], "")

    def test_navigation_from_home_list_and_detail(self):
        study = self.study(descricao="a" * 450, autores="Equipe Alfa")
        tipo = self.result(study, "Controle", 1, 2)
        TratamentoCondicao.objects.create(condicao=self.c, tratamento=self.t)
        PaginaListaTratamento.objects.create(
            condicao_saude=self.c, template="core/lista_tratamentos_v2.html", tipo_eficacia=tipo,
        )
        ef = "reducao-persistente-dos-sintomas"
        data = self.data("?ef=" + ef)
        web_reverse = partial(reverse, urlconf=__name__)
        with patch.object(home, "reverse", web_reverse), patch.object(treatments, "reverse", web_reverse), \
                patch.object(treatment_detail, "reverse", web_reverse):
            catalog = self.request_session(self.session_token, "home/").json()["data"]
            listing = self.request_session(self.session_token, f"conditions/{self.c.pk}/treatments/").json()["data"]
            detail = self.client.get(
                data["url_detalhes"], HTTP_AUTHORIZATION=f"Token {self.session_token}",
            ).json()["data"]
        for item in (catalog["tratamentos_home"][0], listing["grupos"][0]["tratamentos"][0], detail):
            for key in ("tratamento_id", "condicao_id", "tratamento_slug", "condicao_slug", "ef_slug"):
                self.assertEqual(item[key], data[key])
        preview, = detail["pesquisas"]["evidencias"]
        full, = data["evidencias"]
        self.assertEqual(len(preview["resumo"]), 400)
        self.assertEqual(len(full["resumo"]), 200)
        self.assertNotIn("autores", preview)
        self.assertEqual(set(preview["resultados"][0]), {"tipo", "percentual"})
        self.assertEqual(full["autores"], "Equipe Alfa")

    def test_query_count_and_serialization(self):
        country = Pais.objects.create(nome="Brazil")
        for size in (1, 12):
            for _ in range(size - self.t.evidencias.count()):
                study = self.study()
                study.paises.add(country)
                self.result(study, "Controle", 1, 2)
                self.result(study, "Cura", 1, 4)
            # Página com o par, evidências, países, resultados com os tipos.
            with self.assertNumQueries(4):
                data = research.get_research(self.c.pk, self.t.pk)
            with self.assertNumQueries(0):
                rows = TreatmentResearchSerializer(instance=data).data["evidencias"]
            self.assertEqual(len(rows), size)
            self.assertTrue(all(len(row["resultados"]) == 2 for row in rows))

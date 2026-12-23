from datetime import date
from functools import partial
from unittest.mock import patch
from urllib.parse import urlencode

from django.urls import path, reverse

from core.models import (
    Avaliacao, CondicaoSaude, Contraindicacao, DetalhesTratamentoReacaoAdversa,
    DetalhesTratamentoResumo, EficaciaPorEvidencia, EvidenciasClinicas, Pais,
    PaginaDetalheTratamento, ReacaoAdversa, TipoEficacia, TipoTratamento, TratamentoCondicao,
)
from core.public_views_detalhes2 import _montar_eficacias_cards
from mobile_accounts.local_tests.scope import validate_django

from . import treatment_detail
from .detail_serializers import TreatmentDetailSerializer
from .tests import BASE, MobileSessionTestCase


# URL pública apenas para reverse, sem substituir settings ou o roteamento da API.
urlpatterns = [
    path("pesquisas-e-artigos-sobre-tratamentos/<slug:condicao_slug>/<slug:tratamento_slug>",
         treatment_detail.get_treatment_detail, name="pesquisas_tratamento"),
]

TEMP = "reducao-temporaria-dos-sintomas"
PERSIST = "reducao-persistente-dos-sintomas"


@patch.object(treatment_detail, "reverse", partial(reverse, urlconf=__name__))
class TreatmentDetailTests(MobileSessionTestCase):
    def setUp(self):
        super().setUp()
        validate_django()
        self.c = CondicaoSaude.objects.create(nome="Alfa")
        self.t = DetalhesTratamentoResumo.objects.create(
            nome="Produto", descricao="Geral", comentario="privado", fabricante="Exemplo",
            principio_ativo="Componente", slug="produto-x",
        )
        self.page = PaginaDetalheTratamento.objects.create(
            condicao=self.c, tratamento=self.t, meta_description="privado",
        )
        self.path = self.route(self.c.pk, self.t.pk)

    def route(self, cid, tid):
        return f"conditions/{cid}/treatments/{tid}/"

    def study(self, **fields):
        fields.setdefault("condicao_saude", self.c)
        fields.setdefault("tratamento", self.t)
        fields.setdefault("numero_participantes", 30)
        fields.setdefault("descricao", "Resumo")
        return EvidenciasClinicas.objects.create(**fields)

    def result(self, study, name, hits, started=10):
        kind, _ = TipoEficacia.objects.get_or_create(tipo_eficacia=name)
        return EficaciaPorEvidencia.objects.create(
            evidencia=study, tipo_eficacia=kind, participantes_com_beneficio=hits,
            participantes_iniciaram_tratamento=started,
        )

    def data(self, ef=None):
        if not hasattr(self, "session_token"):
            self.session_token = self.issue()
        query = "" if ef is None else "?" + urlencode({"ef": ef})
        response = self.request_session(self.session_token, self.path + query)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        body = response.json()
        data = body.pop("data")
        self.assertEqual(body, {
            "application": "Telix Mobile", "api_version": "v1", "status": "success",
        })
        self.assertNotIn("privado", str(data))
        return data

    def test_required_and_revoked_session(self):
        self.assert_error(self.client.get(BASE + self.path), 401, "invalid_session")
        token = self.issue()
        self.assertEqual(self.request_session(token, "auth/logout/").status_code, 200)
        self.assert_error(self.request_session(token, self.path), 401, "invalid_session")

    def test_denied_before_read(self):
        token = self.issue()
        self.user.groups.remove(self.group)
        with patch("api.mobile.views.get_treatment_detail") as service:
            self.assert_error(self.request_session(token, self.path), 403, "access_denied")
            service.assert_not_called()

    def test_read_only_and_maintenance(self):
        token = self.issue()
        for method in (self.client.post, self.client.put, self.client.patch, self.client.delete):
            response = method(BASE + self.path, HTTP_AUTHORIZATION=f"Token {token}")
            self.assert_error(response, 405, "method_not_allowed")
        self.config.maintenance_mode = True
        self.config.save()
        self.assert_error(self.request_session(token, self.path), 503, "maintenance")

    def test_missing_wrong_pair_unpublished_and_invalid_slug(self):
        token = self.issue()
        other = CondicaoSaude.objects.create(nome="Outra")
        product = DetalhesTratamentoResumo.objects.create(nome="Outro")
        PaginaDetalheTratamento.objects.create(condicao=other, tratamento=product)
        for cid, tid in ((self.c.pk, product.pk), (other.pk, self.t.pk),
                         (other.pk + 1, self.t.pk), (self.c.pk, product.pk + 1)):
            self.assert_error(self.request_session(token, self.route(cid, tid)), 404, "not_found")
        self.result(self.study(), "Cura", 1)
        self.page.publicada = False
        self.page.save()
        self.assert_error(self.request_session(token, self.path), 404, "not_found")
        self.page.publicada = True
        self.page.save()
        DetalhesTratamentoResumo.objects.filter(pk=self.t.pk).update(slug=None)
        self.assert_error(self.request_session(token, self.path), 404, "not_found")

    def test_published_without_list_or_evidence(self):
        data = self.data()
        self.assertEqual((data["condicao_id"], data["tratamento_id"]), (self.c.pk, self.t.pk))
        self.assertEqual((data["condicao_slug"], data["tratamento_slug"]), ("alfa", "produto-x"))
        self.assertEqual(data["descricao"], "Geral")
        self.assertIsNone(data["ef_slug"])
        self.assertIsNone(data["ef_solicitado"])
        self.assertIsNone(data["prazo"])
        self.assertIsNone(data["custo"]["valor_brl"])
        self.assertIsNone(data["imagem"])
        self.assertEqual(data["pesquisas"]["evidencias"], [])
        self.assertEqual(data["contraindicacoes"], [])
        self.assertEqual(data["reacoes_adversas"], [])
        self.assertEqual(data["avaliacoes"], {"media": 0, "total": 0, "estrelas_preenchidas": 0})
        cards = data["eficacia"]["beneficios"]
        self.assertEqual(len(cards), 5)
        for card in cards:
            self.assertFalse(card["tem_dados"])
            for field in ("min", "max", "min_str", "max_str"):
                self.assertIsNone(card[field])

    def test_context_and_selection_are_independent(self):
        study = self.study()
        self.result(study, "Cura", 8)
        self.result(study, "Controle", 4)
        default = self.data()
        url = "/pesquisas-e-artigos-sobre-tratamentos/alfa/produto-x"
        self.assertEqual(default["ef_slug"], PERSIST)
        self.assertEqual(default["pesquisas"]["url"], url)
        for ef, selected, suffix in (
            (" CuRa ", "cura", "?ef=cura"), ("invalido", PERSIST, "?ef=invalido"),
            (TEMP, TEMP, "?ef=" + TEMP), ("  ", PERSIST, ""),
            ("x&extra=1", PERSIST, "?ef=x%26extra%3D1"),
        ):
            with self.subTest(ef=ef):
                data = self.data(ef)
                self.assertEqual(data["ef_solicitado"], ef.strip().lower() or None)
                self.assertEqual(data["ef_slug"], selected)
                self.assertEqual(data["eficacia"], default["eficacia"])
                self.assertEqual(data["pesquisas"]["evidencias"], default["pesquisas"]["evidencias"])
                self.assertEqual(data["pesquisas"]["url"], url + suffix)

    def test_ranges_categories_and_original_helper(self):
        study = self.study()
        rows = [
            self.result(study, "Redução dos sintomas", 1, 3),
            self.result(self.study(), "Redução dos sintomas", 7),
            self.result(study, "Eliminação dos sintomas", 4),
            self.result(study, "Controle", 5),
            self.result(study, "Remissão", 6),
            self.result(study, "Cura", 0, 0),
            self.result(study, "Prevenção", 9),
        ]
        cards = self.data()["eficacia"]["beneficios"]
        self.assertEqual([c["slug"] for c in cards], [
            TEMP, "eliminacao-temporaria-dos-sintomas", PERSIST,
            "eliminacao-persistente-dos-sintomas", "cura",
        ])
        self.assertEqual([c["max"] for c in cards], [70, 40, 50, 60, 0])
        self.assertAlmostEqual(cards[0]["min"], 100 / 3)
        self.assertEqual(cards[0]["min_str"], "33,33")
        self.assertTrue(cards[-1]["tem_dados"])
        for card, web in zip(cards, _montar_eficacias_cards(rows)):
            self.assertEqual(card, {key: web[key] for key in card})

    def test_only_evidence_of_exact_pair(self):
        other = CondicaoSaude.objects.create(nome="Outra")
        product = DetalhesTratamentoResumo.objects.create(nome="Outro")
        self.result(self.study(condicao_saude=other), "Controle", 9)
        self.result(self.study(tratamento=product), "Cura", 7)
        self.result(self.study(), "Prevenção", 2)
        data = self.data()
        self.assertIsNone(data["ef_slug"])
        study, = data["pesquisas"]["evidencias"]
        self.assertEqual(study["resultados"], [{"tipo": "Prevenção", "percentual": 20}])
        self.assertEqual(self.data("cura")["ef_slug"], "cura")

    def test_evidence_order_rigor_countries_and_summary(self):
        undated = self.study()
        older = self.study(data_publicacao=date(2020, 1, 1))
        same = self.study(data_publicacao=date(2021, 2, 1))
        recent = self.study(
            data_publicacao=date(2021, 2, 1), rigor_da_pesquisa=6, numero_participantes=0,
            descricao="a" * 420, referencia_bibliografica="Referência", autores="privado",
            titulo="privado", link_estudo="https://example.invalid/estudo",
        )
        recent.paises.add(Pais.objects.create(nome="Brazil"))
        self.result(recent, "Cura", 1)
        self.result(recent, "Controle", 8)
        items = self.data()["pesquisas"]["evidencias"]
        self.assertEqual([i["id"] for i in items], [recent.pk, same.pk, older.pk, undated.pk])
        self.assertIsNone(items[-1]["publicacao"])
        self.assertEqual(items[-1]["resultados"], [])
        row = items[0]
        self.assertEqual([r["percentual"] for r in row["resultados"]], [80, 10])
        self.assertEqual((row["rigor"], row["participantes"], row["publicacao"]), (6, 0, "02/2021"))
        self.assertEqual(row["paises"], ["Brasil"])
        self.assertEqual(len(row["resumo"]), 400)
        self.assertEqual(row["referencia"], "Referência")
        self.assertEqual(row["link"], "https://example.invalid/estudo")

    def test_safety_table_and_reactions(self):
        self.t.indicado_adultos = "NÃO"
        self.t.motivo_adultos = "Motivo"
        self.t.alertas = "Aviso"
        self.t.save()
        self.t.contraindicacoes.add(Contraindicacao.objects.create(nome="A", descricao="Texto"))
        for name, low, high in (("X", 0, 1), ("Y", 2, 7), ("Z", 0, 0)):
            DetalhesTratamentoReacaoAdversa.objects.create(
                tratamento=self.t, reacao_adversa=ReacaoAdversa.objects.create(nome=name),
                reacao_min=low, reacao_max=high,
            )
        data = self.data()
        self.assertEqual([p["grupo"] for p in data["seguranca"]],
                         ["criancas", "adolescentes", "idosos", "adultos", "lactantes", "gravidez"])
        adult = data["seguranca"][3]
        self.assertEqual((adult["indicado"], adult["motivo"]), ("NÃO", "Motivo"))
        self.assertEqual(data["alertas"], "Aviso")
        self.assertEqual(data["contraindicacoes"][0]["descricao"], "Texto")
        reactions = data["reacoes_adversas"]
        self.assertEqual([r["reacao"]["nome"] for r in reactions], ["Y", "X", "Z"])
        self.assertEqual([r["faixa"] for r in reactions], ["2,00% a 7,00%", "< 0,01%", "< 0,01%"])
        self.assertEqual(reactions[1]["max"], 1)

    def test_general_cost_time_and_specific_description(self):
        relation = TratamentoCondicao.objects.create(
            tratamento=self.t, condicao=self.c, descricao="Específica",
            prazo_efeito_min=80, quando_usar="privado",
        )
        self.t.tipo_tratamento.add(TipoTratamento.objects.create(nome="Tipo"))
        self.t.quando_usar = "Uso"
        self.t.custo_medicamento = "0.00"
        self.t.prazo_efeito_min = 1
        self.t.prazo_efeito_max = 3
        self.t.prazo_efeito_unidade = "dia"
        self.t.save()
        data = self.data()
        self.assertEqual(data["tipos"], ["Tipo"])
        self.assertEqual(data["descricao"], "Específica")
        self.assertEqual(data["quando_usar"], "Uso")
        self.assertEqual(data["prazo"]["texto"], "1 dia a 3 dias")
        self.assertEqual(data["custo"]["valor_brl"], "0.00")
        relation.aparecer_na_lista = False
        relation.save()
        self.t.prazo_efeito_min = None
        self.t.custo_medicamento = "12.30"
        self.t.save()
        data = self.data()
        self.assertEqual(data["descricao"], "Geral")
        self.assertEqual(data["prazo"]["texto"], "3 dias")
        self.assertIsNone(data["prazo"]["min"])
        self.assertEqual(data["custo"]["valor_brl"], "12.30")

    def test_review_privacy_and_link_policy(self):
        for stars in (3, 4, None):
            Avaliacao.objects.create(
                tratamento=self.t, usuario_nome="privado", comentario="privado", estrelas=stars,
            )
        self.t.opiniao_especialista = "https://example.invalid/opiniao"
        self.t.genericos_similares = "javascript:void(0)"
        self.t.interacao_medicamentosa = "https://example.invalid/privado"
        self.t.save()
        self.study(link_estudo="file:///privado")
        data = self.data()
        self.assertEqual(data["avaliacoes"], {"media": 3.5, "total": 3, "estrelas_preenchidas": 4})
        self.assertEqual(data["links"], {
            "opiniao_especialista": "https://example.invalid/opiniao", "genericos_similares": None,
        })
        self.assertIsNone(data["pesquisas"]["evidencias"][0]["link"])
        self.assertNotIn("comentario", data)

    def test_batched_queries_and_serialization(self):
        for size in (1, 7):
            for _ in range(size - self.t.evidencias.count()):
                self.result(self.study(), "Controle", 6)
            # Página, tipos, contraindicações, reações, relação, estudos, países,
            # resultados com seus tipos e avaliação agregada.
            with self.assertNumQueries(9):
                detail = treatment_detail.get_treatment_detail(self.c.pk, self.t.pk)
            with self.assertNumQueries(0):
                research = TreatmentDetailSerializer(detail).data["pesquisas"]
            self.assertEqual(len(research["evidencias"]), size)
            self.assertEqual(research["limite_inicial"], 5)

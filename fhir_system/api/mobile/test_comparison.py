from secrets import token_hex
from unittest.mock import patch

from django.db import connection
from django.test.utils import CaptureQueriesContext

from core import views_comparacoes as web
from core.models import (
    CondicaoSaude, Contraindicacao, DetalhesTratamentoReacaoAdversa,
    DetalhesTratamentoResumo, EficaciaPorEvidencia, EvidenciasClinicas,
    PaginaDetalheTratamento, PaginaListaTratamento, ReacaoAdversa, TipoEficacia,
    TratamentoCondicao,
)
from mobile_accounts.local_tests.scope import validate_django

from .comparison import GRAUS, _frequencia, get_comparison, get_comparison_catalog
from .comparison_serializers import ComparisonCatalogSerializer, ComparisonSerializer
from .tests import BASE, MobileSessionTestCase


class ComparisonTests(MobileSessionTestCase):
    def setUp(self):
        validate_django()
        super().setUp()
        self.c = CondicaoSaude.objects.create(nome="Alfa")
        self.page = self.new_page()
        self.a = self.product("Beta")
        self.b = self.product("Alfa")
        self.path = f"conditions/{self.c.pk}/comparison/"
        self.catalog = self.path + "treatments/"
        self.query = f"?tratamento_1={self.a.pk}&tratamento_2={self.b.pk}"
        self.paths = (self.catalog, self.path + self.query)
        self.token = self.issue()

    def new_page(self, **kwargs):
        return PaginaListaTratamento.objects.create(
            condicao_saude=self.c, template=web.TEMPLATE_LISTA, **kwargs,
        )

    def product(self, name, condition=None, published=True, **kwargs):
        t = DetalhesTratamentoResumo.objects.create(nome=name, comentario="interno", **kwargs)
        c = condition or self.c
        TratamentoCondicao.objects.create(tratamento=t, condicao=c)
        PaginaDetalheTratamento.objects.create(tratamento=t, condicao=c, publicada=published)
        return t

    def result(self, t, hits, kind="Cura", *, page=None, started=10, n=10, rigor=3, c=None):
        tipo, _ = TipoEficacia.objects.get_or_create(tipo_eficacia=kind)
        if page is not False:
            (page or self.page).tipos_eficacia.add(tipo)
        study = EvidenciasClinicas.objects.create(
            tratamento=t, condicao_saude=c or self.c, numero_participantes=n,
            rigor_da_pesquisa=rigor, descricao="interno",
        )
        return EficaciaPorEvidencia.objects.create(
            evidencia=study, tipo_eficacia=tipo, participantes_com_beneficio=hits,
            participantes_iniciaram_tratamento=started,
        )

    def data(self, catalog=False):
        response = self.request_session(self.token, self.paths[0 if catalog else 1])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        body = response.json()
        data = body.pop("data")
        self.assertEqual(body, {"application": "Telix Mobile", "api_version": "v1", "status": "success"})
        self.assertNotIn("interno", str(data))
        return data

    def test_catalog_order_duplicates_and_image(self):
        self.new_page()
        self.product("Rascunho", published=False)
        self.product("Fora", CondicaoSaude.objects.create(nome="Outra"))
        invalid = self.product("Inválido")
        DetalhesTratamentoResumo.objects.filter(pk=invalid.pk).update(slug="a/b")
        self.a.fabricante = "Z"
        self.a.imagem = "tratamentos/original.png"
        self.a.imagem_detalhes = "tratamentos/outra.png"
        self.a.save()
        x = self.product("Beta", fabricante="A")
        y = self.product("Beta", fabricante="A")
        data = self.data(True)
        self.assertEqual(data["condicao"]["id"], self.c.pk)
        self.assertEqual(data["total"], 4)
        items = data["tratamentos"]
        self.assertEqual([t["tratamento_id"] for t in items], [self.b.pk, x.pk, y.pk, self.a.pk])
        self.assertEqual(items[-1]["imagem"], web.obter_imagem_tratamento(self.a))
        self.assertEqual(set(items[-1]), {
            "tratamento_id", "tratamento_slug", "condicao_id", "condicao_slug",
            "nome", "fabricante", "principio_ativo", "imagem",
        })

    def test_condition_bounds_template_publication_slug(self):
        for path in self.paths:
            for pk in (0, 2**63, self.c.pk + 100):
                url = path.replace(f"/{self.c.pk}/", f"/{pk}/")
                self.assert_error(self.request_session(self.token, url), 404, "not_found")
        for fields in ({"publicada": False}, {"publicada": True, "template": "outra.html"}):
            PaginaListaTratamento.objects.update(**fields)
            for path in self.paths:
                self.assert_error(self.request_session(self.token, path), 404, "not_found")
        self.new_page()
        CondicaoSaude.objects.filter(pk=self.c.pk).update(slug=None)
        for path in self.paths:
            self.assert_error(self.request_session(self.token, path), 404, "not_found")

    def test_unknown_repeated_invalid_and_missing(self):
        for query in ("", "?tratamento_1=1", "?tratamento_2=2", "?tratamento_1=1&tratamento_2=01",
                      self.query + "&tratamento_1=" + str(self.a.pk), self.query + "&tratamento_2=999",
                      self.query + "&ef=cura", self.query + "&ef_slug=cura", self.query + "&outro=1"):
            self.assert_error(self.request_session(self.token, self.path + query), 400, "invalid_request")
        for value in ("", "0", "-1", "1.0", "1e2", "abc", "١", str(2**63), "9" * 100):
            path = self.path + f"?tratamento_1={value}&tratamento_2=2"
            self.assert_error(self.request_session(self.token, path), 400, "invalid_request")
        self.assert_error(self.request_session(self.token, self.catalog + "?ef=x"), 400, "invalid_request")

    def test_other_condition_unpublished_and_bad_slug(self):
        other = CondicaoSaude.objects.create(nome="Outra")
        detail = self.b.paginas_publicas.all()
        for fields in ({"publicada": False}, {"publicada": True, "condicao": other}):
            detail.update(**fields)
            self.assert_error(self.request_session(self.token, self.paths[1]), 404, "not_found")
        detail.update(condicao=self.c)
        DetalhesTratamentoResumo.objects.filter(pk=self.b.pk).update(slug=None)
        self.assert_error(self.request_session(self.token, self.paths[1]), 404, "not_found")

    def test_order_navigation_and_missing_data(self):
        a, b = self.data()["tratamentos"]
        self.assertEqual([a["tratamento_id"], b["tratamento_id"]], [self.a.pk, self.b.pk])
        path = BASE + f"conditions/{self.c.pk}/treatments/{self.a.pk}/"
        self.assertEqual(a["url_detalhes"], path)
        self.assertEqual(a["url_pesquisas"], path + "research/")
        self.assertEqual(a["evidencias"], web.obter_resumo_evidencias(self.a.pk, self.c.pk))
        self.assertTrue(all(not item["disponivel"] and item["min"] is None for item in a["eficacia"]))
        self.assertIsNone(a["prazo"]["texto"])
        self.assertIsNone(a["custo"]["valor_brl"])

    def test_numeric_parity_with_segments_and_multiple_pages(self):
        for i, kind in enumerate(("Redução dos sintomas", "Eliminação dos sintomas", "Controle",
                                  "Remissão", "Cura", "Prevenção", "Desconhecido")):
            self.result(self.a, i, kind)
        page = self.new_page()
        self.result(self.a, 9, "Cura total", page=page)
        self.result(self.a, 10, "Cura adicional", page=page)
        self.result(self.b, 8, page=page)
        page.tratamentos_ocultos.add(self.b)
        self.result(self.a, 17, "Cura extra", page=False)
        self.result(self.a, 18, page=self.new_page(publicada=False), kind="Cura inativa")
        expected = {}
        for p in (self.page, page):
            for segment in web.montar_segmentos_lista_v2(p, self.c):
                for item in segment["itens"]:
                    if web.identificar_tratamento(item) == str(self.a.pk):
                        bounds = web.extrair_limites(item)
                        expected.setdefault(web.categoria_segmento(segment), []).extend(bounds.values())
        items = self.data()["tratamentos"][0]["eficacia"]
        self.assertEqual([i["ordem"] for i in items], [1, 2, 3, 4, 5])
        self.assertEqual([i["id"] for i in items], list(web.CATEGORIAS.values()))
        for item in items:
            values = expected[item["id"]]
            self.assertEqual((item["min"], item["max"]), (min(values), max(values)))
        self.assertEqual([item["min"] for item in items], [0, 10, 20, 30, 40])
        self.assertEqual(items[-1]["max"], 100)

    def test_hidden_legacy_and_relation_fallback(self):
        row = self.result(self.a, 7, page=False)
        self.page.tipo_eficacia = row.tipo_eficacia
        self.page.save()
        self.page.tratamentos_ocultos.add(self.a)
        self.result(self.b, 9, page=False)
        self.b.condicoes_relacionadas.update(aparecer_na_lista=False)
        for t in self.data()["tratamentos"]:
            self.assertFalse(t["eficacia"][-1]["disponivel"])
        TratamentoCondicao.objects.create(
            tratamento=self.b, condicao=CondicaoSaude.objects.create(nome=self.c.nome),
        )
        self.result(self.a, 2, "Cura alternativa", page=self.new_page())
        a, b = self.data()["tratamentos"]
        self.assertEqual(a["eficacia"][-1]["max"], 20)
        self.assertEqual(b["eficacia"][-1]["max"], 90)

    def test_zero_denominator_and_quality(self):
        self.result(self.a, 5, started=0)
        self.result(self.b, 12)
        self.result(self.b, -1)
        a, b = [t["eficacia"][-1] for t in self.data()["tratamentos"]]
        self.assertTrue(a["disponivel"])
        self.assertEqual((a["min"], a["max_str"]), (0, "0,00%"))
        self.assertEqual((b["min"], b["max"], b["fora_da_faixa"]), (-10, 120, True))

    def test_article_parity(self):
        row = self.result(self.a, 2, n=0, rigor=7)
        EficaciaPorEvidencia.objects.create(evidencia=row.evidencia, tipo_eficacia=row.tipo_eficacia)
        self.result(self.a, 3, n=-4, rigor=8)
        self.result(self.a, 8, c=CondicaoSaude.objects.create(nome="Outra"))
        self.result(self.b, 2, n=-1, rigor=0)
        for t, column in zip((self.a, self.b), self.data()["tratamentos"]):
            self.assertEqual(column["evidencias"], web.obter_resumo_evidencias(t.pk, self.c.pk))
        a, b = self.data()["tratamentos"]
        self.assertEqual(a["evidencias"], {
            "quantidade_artigos": 2, "quantidade_participantes": 0, "rigor_maximo": 7,
        })
        self.assertIsNone(b["evidencias"]["quantidade_participantes"])
        self.assertIsNone(b["evidencias"]["rigor_maximo"])

    def test_time_and_cost(self):
        self.a.custo_medicamento = 0
        self.a.especificacao_do_custo = " pacote "
        self.a.prazo_efeito_unidade = "dia"
        self.a.condicoes_relacionadas.update(prazo_efeito_min=99, prazo_efeito_unidade="hora")
        for low, high in ((0, None), (None, 1), (1, 1), (1, 2), (None, None)):
            self.a.prazo_efeito_min, self.a.prazo_efeito_max = low, high
            self.a.save()
            a = self.data()["tratamentos"][0]
            self.assertEqual(a["prazo"], {
                "min": low, "max": high, "unidade": "dia", "texto": web.obter_prazo_efeito(self.a),
            })
            self.assertEqual(a["custo"], {
                "valor_brl": "0.00", "formatado": "R$ 0,00", "especificacao": "pacote",
            })

    def test_safety_and_registration_only(self):
        self.a.indicado_criancas = " sim "
        self.a.indicado_idosos = "nao"
        self.a.indicado_gravidez = ""
        self.a.save()
        self.a.contraindicacoes.add(Contraindicacao.objects.create(nome="Ácido"))
        self.b.contraindicacoes.add(Contraindicacao.objects.create(nome="acido"),
                                    Contraindicacao.objects.create(nome="Beta"))
        data = self.data()
        a = data["tratamentos"][0]
        self.assertEqual(a["contraindicacoes"], web.obter_contraindicacoes(self.a.pk))
        self.assertEqual(len(a["seguranca"]), 6)
        self.assertIs(a["seguranca"]["criancas_menores_12"], True)
        self.assertIs(a["seguranca"]["idosos_65"], False)
        self.assertIsNone(a["seguranca"]["gravidez"])
        self.assertEqual(data["contraindicacoes"], [
            {"nome": "acido", "registrada_1": True, "registrada_2": True},
            {"nome": "Beta", "registrada_1": False, "registrada_2": True},
        ])
        self.assertNotIn("pode usar", str(data).lower())

    def test_reactions_by_grade(self):
        reaction = ReacaoAdversa.objects.create(nome="Alfa")
        for t, grade in ((self.a, "COMUM"), (self.b, "COMUM"), (self.b, "RARA"), (self.a, "OUTRA")):
            DetalhesTratamentoReacaoAdversa.objects.create(
                tratamento=t, reacao_adversa=reaction, grau_comunalidade=grade,
                reacao_min=0, reacao_max=1.25 if t == self.b else 0,
            )
        groups = self.data()["reacoes_adversas"]
        self.assertEqual(tuple(g["grau"] for g in groups), GRAUS)
        common, rare = [g["reacoes"][0] for g in groups if g["reacoes"]]
        self.assertEqual(common["reacao_id"], rare["reacao_id"])
        self.assertIsNone(rare["tratamento_1"])
        self.assertEqual(common["tratamento_1"]["texto"], "0%")
        self.assertEqual(common["tratamento_2"]["texto"], "0% a 1,25%")
        self.assertEqual(common["tratamento_2"]["max"], web.obter_reacoes_adversas(self.b)[0]["max"])
        r = DetalhesTratamentoReacaoAdversa(reacao_min=None, reacao_max=None)
        self.assertEqual(_frequencia(r), {"min": None, "max": None, "texto": None})
        r.reacao_max = 0
        self.assertEqual(_frequencia(r)["texto"], "0%")

    def test_session_required_invalid_and_revoked(self):
        for path in self.paths:
            self.assert_error(self.client.get(BASE + path), 401, "invalid_session")
            self.assert_error(self.request_session(token_hex(32), path), 401, "invalid_session")
        self.assertEqual(self.request_session(self.token, "auth/logout/").status_code, 200)
        for path in self.paths:
            self.assert_error(self.request_session(self.token, path), 401, "invalid_session")

    def test_access_denied(self):
        self.user.groups.remove(self.group)
        self.assert_error(self.request_session(self.token, self.catalog), 403, "access_denied")

        # A primeira negação revoga todas as sessões do perfil.
        self.user.groups.add(self.group)
        token = self.issue()
        self.user.groups.remove(self.group)
        self.assert_error(self.request_session(token, self.path + self.query), 403, "access_denied")

    def test_maintenance(self):
        self.config.maintenance_mode = True
        self.config.save()
        for path in self.paths:
            self.assert_error(self.request_session(self.token, path), 503, "maintenance")

    def test_query_scaling_and_pair_scope(self):
        previous = None
        for size in (1, 32):
            for i in range(0 if previous is None else 1, size):
                self.result(self.a, 4)
                self.a.contraindicacoes.add(Contraindicacao.objects.create(nome=f"C{i}"))
                DetalhesTratamentoReacaoAdversa.objects.create(
                    tratamento=self.a, reacao_adversa=ReacaoAdversa.objects.create(nome=f"R{i}"),
                )
                self.result(self.product(f"Outro {i}"), 9)
            with CaptureQueriesContext(connection) as catalog:
                listing = get_comparison_catalog(self.c.pk)
            with self.assertNumQueries(0):
                self.assertEqual(ComparisonCatalogSerializer(listing).data["total"], size + 2)
            prop = EficaciaPorEvidencia.percentual_eficacia_calculado
            processed = []

            def calculate(row):
                processed.append(row.evidencia.tratamento_id)
                return prop.fget(row)

            with patch.object(EficaciaPorEvidencia, "percentual_eficacia_calculado", property(calculate)):
                with CaptureQueriesContext(connection) as service:
                    pair = get_comparison(self.c.pk, self.a.pk, self.b.pk)
            with CaptureQueriesContext(connection) as serialization:
                data = ComparisonSerializer(pair).data
            self.assertEqual(processed, [self.a.pk] * size)
            self.assertEqual(len(data["contraindicacoes"]), size)
            self.assertEqual(len(data["reacoes_adversas"][1]["reacoes"]), size)
            counts = len(catalog), len(service), len(serialization)
            print(f"volume={size} consultas (catálogo, comparação, serialização)={counts}")
            self.assertEqual(len(serialization), 0)
            if previous is not None:
                self.assertEqual(counts, previous)
            previous = counts

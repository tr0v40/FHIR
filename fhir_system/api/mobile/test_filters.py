from functools import partial
from unittest.mock import patch

from django.urls import reverse

from core.models import (
    CondicaoSaude, Contraindicacao, DetalhesTratamentoReacaoAdversa,
    DetalhesTratamentoResumo, EficaciaPorEvidencia, EvidenciasClinicas,
    PaginaDetalheTratamento, PaginaListaTratamento, ReacaoAdversa,
    TipoEficacia, TipoTratamento, TratamentoCondicao,
)
from core.public_views_listas2 import montar_segmentos_lista_v2
from core.services import home
from mobile_accounts.local_tests.scope import validate_django

from . import treatment_detail, treatments
from .filter_serializers import FilteredTreatmentsSerializer
from .filtered_treatments import get_filtered_treatments
from .tests import BASE, MobileSessionTestCase


BOM = "Redução dos sintomas"
OTIMO = "Eliminação dos sintomas"


class FilterTests(MobileSessionTestCase):
    def setUp(self):
        super().setUp()
        validate_django()
        self.c = CondicaoSaude.objects.create(nome="Alfa")
        self.page = PaginaListaTratamento.objects.create(
            condicao_saude=self.c, template="core/lista_tratamentos_v2.html",
        )
        self.path = f"conditions/{self.c.pk}/treatments/filtered/"
        self.token = self.issue()

    def evidence(self, t, hits, tipo=BOM, *, started=10, condition=None, configured=True,
                 n=10, rigor=3):
        kind, _ = TipoEficacia.objects.get_or_create(tipo_eficacia=tipo)
        if configured:
            self.page.tipos_eficacia.add(kind)
        study = EvidenciasClinicas.objects.create(
            tratamento=t, condicao_saude=condition or self.c, numero_participantes=n,
            rigor_da_pesquisa=rigor, descricao="interno",
        )
        EficaciaPorEvidencia.objects.create(
            evidencia=study, tipo_eficacia=kind, participantes_com_beneficio=hits,
            participantes_iniciaram_tratamento=started,
        )
        return kind

    def product(self, name, hits=5, tipo=BOM, *, visible=True, published=True, **fields):
        t = DetalhesTratamentoResumo.objects.create(nome=name, comentario="interno", **fields)
        TratamentoCondicao.objects.create(
            tratamento=t, condicao=self.c, aparecer_na_lista=visible,
        )
        PaginaDetalheTratamento.objects.create(
            tratamento=t, condicao=self.c, publicada=published, meta_title="interno",
        )
        if hits is not None:
            self.evidence(t, hits, tipo)
        return t

    def data(self, query=""):
        response = self.request_session(self.token, self.path + query)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        body = response.json()
        data = body.pop("data")
        self.assertEqual(body, {
            "application": "Telix Mobile", "api_version": "v1", "status": "success",
        })
        self.assertNotIn("interno", str(data))
        return data

    def names(self, query=""):
        return [t["nome"] for t in self.data(query)["tratamentos"]]

    def test_session_required_and_revoked(self):
        self.assert_error(self.client.get(BASE + self.path), 401, "invalid_session")
        self.assertEqual(self.request_session(self.token, "auth/logout/").status_code, 200)
        self.assert_error(self.request_session(self.token, self.path), 401, "invalid_session")

    def test_access_denied(self):
        self.user.groups.remove(self.group)
        self.assert_error(self.request_session(self.token, self.path), 403, "access_denied")

    def test_read_only_and_maintenance(self):
        response = self.client.post(BASE + self.path, HTTP_AUTHORIZATION=f"Token {self.token}")
        self.assert_error(response, 405, "method_not_allowed")
        self.config.maintenance_mode = True
        self.config.save()
        self.assert_error(self.request_session(self.token, self.path), 503, "maintenance")

    def test_condition_and_publication(self):
        for pk in (self.c.pk + 100, 0, 2**63):
            path = f"conditions/{pk}/treatments/filtered/"
            self.assert_error(self.request_session(self.token, path), 404, "not_found")
        for fields in ({"publicada": False}, {"publicada": True, "template": "outro.html"}):
            PaginaListaTratamento.objects.filter(pk=self.page.pk).update(**fields)
            self.assert_error(self.request_session(self.token, self.path), 404, "not_found")

    def test_visibility_pair_and_options(self):
        other = CondicaoSaude.objects.create(nome=self.c.nome)
        hidden = self.product("Oculto")
        self.page.tratamentos_ocultos.add(hidden)
        hidden.contraindicacoes.add(Contraindicacao.objects.create(nome="interno"))
        self.product("Rascunho", published=False)
        invisible = self.product("Invisível", visible=False)
        TratamentoCondicao.objects.create(tratamento=invisible, condicao=other, descricao="interno")
        self.evidence(self.product("Outro", None), 9, condition=other)
        self.evidence(self.product("Fora", None), 9, OTIMO, configured=False)
        self.product("Prevenção", 9, "Prevenção")
        cure = self.product("Só cura", 7, "Cura")
        option = Contraindicacao.objects.create(nome="Restrição")
        cure.contraindicacoes.add(option)
        valid = self.product("Válido")
        self.evidence(valid, 10, condition=other, rigor=7)
        data = self.data()
        self.assertEqual(data["opcoes"]["contraindicacoes"], [{"id": option.pk, "nome": option.nome}])
        card, = data["tratamentos"]
        self.assertEqual((card["tratamento_id"], card["participantes"], card["rigor"]), (valid.pk, 10, 3))
        self.assertEqual(card["eficacias"]["crise"]["bom"]["max"], 50)

    def test_empty_defaults_and_clear(self):
        data = self.data("?ordem=&publico=%20&contraindicacao=&ordenar=")
        self.assertEqual(data["aplicados"], {
            "publico": "todos", "contraindicacao": [], "ordenar": "nenhuma", "ordem": "desc",
        })
        self.assertEqual((data["total"], data["total_filtrado"], data["tratamentos"]), (0, 0, []))
        self.assertEqual(data["opcoes"]["contraindicacoes"], [])
        self.product("A", indicado_criancas="")
        data = self.data("?publico=criancas")
        self.assertEqual((data["total"], data["total_filtrado"], data["tratamentos"]), (1, 0, []))
        self.assertEqual(self.names(), ["A"])

    def test_each_public_uses_its_own_flag(self):
        groups = ["criancas", "adolescentes", "adultos", "idosos", "gravidez", "lactantes"]
        for group, yes in zip(groups, [" SIM ", "s", "true", "1", "YES", "Sím"]):
            self.product(group, **{f"indicado_{g}": yes if g == group else "NÃO" for g in groups})
        for group in groups:
            self.assertEqual(self.names("?publico=" + group), [group])

    def test_exclude_any_normalized_name_and_require_public(self):
        a, b, c = [Contraindicacao.objects.create(nome=n) for n in ("Água", "Sal", " AGUA ")]
        for name, restrictions in [("A", [a]), ("B", [b]), ("C", [c]), ("D", [a, b]), ("E", [])]:
            self.product(name, indicado_idosos="SIM").contraindicacoes.add(*restrictions)
        self.product("F", indicado_idosos="NÃO")
        self.assertCountEqual(self.names(f"?contraindicacao={a.pk}"), ["B", "E", "F"])
        data = self.data(f"?publico=idosos&publico=idosos&contraindicacao={a.pk}"
                         f"&contraindicacao=0{a.pk}&contraindicacao={b.pk}&ordenar=custo")
        self.assertEqual(data["aplicados"]["contraindicacao"], [a.pk, b.pk])
        self.assertEqual(len(data["opcoes"]["contraindicacoes"]), 3)
        self.assertEqual([t["nome"] for t in data["tratamentos"]], ["E"])
        self.assertEqual((data["total"], data["total_filtrado"]), (6, 1))

    def test_invalid_parameters(self):
        outside = Contraindicacao.objects.create(nome="Fora")
        for query in ("grupo=crise", "filtro=", "ordenar=rigor", "ordem=maior", "publico=outro",
                      "publico=idosos&publico=adultos", "ordenar=custo&ordenar=risco",
                      "contraindicacao=0", "contraindicacao=-1", "contraindicacao=1,2",
                      "contraindicacao=1.0", f"contraindicacao={2**63}", "contraindicacao=" + "9"*50,
                      f"contraindicacao={outside.pk}"):
            with self.subTest(query=query):
                response = self.request_session(self.token, self.path + "?" + query)
                self.assert_error(response, 400, "invalid_request")

    def test_consolidation_default_order_and_web_ranges(self):
        t = self.product("A", 2)
        self.evidence(t, 4)
        self.evidence(t, 6, OTIMO)
        self.evidence(t, 9, "Controle")
        self.evidence(t, 7, "Remissão")
        self.product("B", 5)
        self.product("C", 8, OTIMO)
        data = self.data()
        self.assertEqual(data["total"], 3)
        self.assertEqual([c["nome"] for c in data["tratamentos"]], ["B", "A", "C"])
        groups = data["tratamentos"][1]["eficacias"]
        expected = [("crise", "bom", 20, 40), ("crise", "otimo", 60, 60),
                    ("melhora_duradoura", "bom", 90, 90), ("melhora_duradoura", "otimo", 70, 70)]
        web = montar_segmentos_lista_v2(self.page, self.c)
        for group, level, low, high in expected:
            row = groups[group][level]
            self.assertEqual((row["min"], row["max"]), (low, high))
            segment = next(s for s in web if s["slug"] == row["beneficio_slug"])
            item = next(i for i in segment["itens"] if i["obj"].pk == t.pk)
            for key in ("min", "max", "min_str", "max_str"):
                self.assertEqual(row[key], item[key])
        self.assertEqual(self.names("?ordenar=eficacia"), ["A", "C", "B"])
        self.assertEqual(self.names("?ordenar=eficacia&ordem=asc"), ["B", "C", "A"])

    def test_price_time_and_risk_order_nulls_zero_and_ties(self):
        a = self.product("A", 7, custo_medicamento="0", prazo_efeito_min=1,
                         prazo_efeito_max=3, prazo_efeito_unidade="dia")
        b = self.product("B", 8, custo_medicamento="12.50", prazo_efeito_min=30,
                         prazo_efeito_unidade="hora")
        self.product("C", 9)
        self.product("D", 4, custo_medicamento="12.50", prazo_efeito_max=1, prazo_efeito_unidade="sessao")
        for t, risk in [(a, "0"), (b, "1.25"), (b, "4.50")]:
            DetalhesTratamentoReacaoAdversa.objects.create(
                tratamento=t, reacao_adversa=ReacaoAdversa.objects.create(nome=risk), reacao_max=risk,
            )
        for key, asc, desc in [("custo", "ABDC", "BDAC"), ("prazo", "BADC", "DABC"),
                               ("risco", "ABCD", "BACD")]:
            for order, names in [("asc", asc), ("desc", desc)]:
                self.assertEqual(self.names(f"?ordenar={key}&ordem={order}"), list(names))
        c, b, a, d = self.data()["tratamentos"]
        self.assertEqual((a["risco_percentual"], a["custo_brl"]), ("0.00", "0.00"))
        self.assertEqual((b["risco_percentual"], b["reacoes_adversas"]), ("4.50", 2))
        self.assertEqual((c["prazo"], c["risco_percentual"], c["custo_brl"]), (None, None, None))

    def test_legacy_page_zero_denominator_and_private_fields(self):
        t = self.product("A", None, descricao="Geral", fabricante="F", principio_ativo="P")
        t.condicoes_relacionadas.update(descricao="Específica")
        self.page.tipo_eficacia = self.evidence(t, 0, started=0, configured=False, n=-1, rigor=8)
        self.page.save()
        DetalhesTratamentoResumo.objects.filter(pk=t.pk).update(slug=None)
        card, = self.data()["tratamentos"]
        self.assertEqual(card["eficacias"]["crise"]["bom"]["max"], 0)
        self.assertIsNone(card["eficacias"]["crise"]["otimo"])
        self.assertEqual((card["descricao"], card["fabricante"], card["principio_ativo"]),
                         ("Específica", "F", "P"))
        for key in ("participantes", "rigor", "url_detalhes", "url_pesquisas"):
            self.assertIsNone(card[key])
        self.assertEqual(set(card), {
            "tratamento_id", "tratamento_slug", "condicao_id", "condicao_slug", "nome",
            "fabricante", "tipos", "imagem", "principio_ativo", "descricao", "eficacias",
            "participantes", "rigor", "contraindicacoes", "reacoes_adversas", "risco_percentual",
            "custo_brl", "prazo", "posicao", "visivel_inicial", "ef_slug", "url_detalhes", "url_pesquisas",
        })

    def test_navigation_across_mobile_contracts(self):
        t = self.product("Produto", 7, "Controle")
        card, = self.data()["tratamentos"]
        self.assertEqual(card["ef_slug"], "controle")
        base = BASE + f"conditions/{self.c.pk}/treatments/{t.pk}/"
        self.assertEqual(card["url_detalhes"], base + "?ef=controle")
        self.assertEqual(card["url_pesquisas"], base + "research/?ef=controle")
        web_reverse = partial(reverse, urlconf="api.mobile.test_research")
        with patch.object(home, "reverse", web_reverse), patch.object(treatments, "reverse", web_reverse), \
                patch.object(treatment_detail, "reverse", web_reverse):
            catalog = self.request_session(self.token, "home/").json()["data"]
            listing = self.request_session(self.token, f"conditions/{self.c.pk}/treatments/").json()["data"]
            detail, research = [
                self.client.get(card[field], HTTP_AUTHORIZATION=f"Token {self.token}").json()["data"]
                for field in ("url_detalhes", "url_pesquisas")
            ]
        for item in (catalog["tratamentos_home"][0], listing["grupos"][0]["tratamentos"][0],
                     detail, research):
            for key in ("tratamento_id", "condicao_id", "tratamento_slug", "condicao_slug"):
                self.assertEqual(item[key], card[key])
        self.assertEqual(detail["ef_slug"], "reducao-persistente-dos-sintomas")
        self.assertEqual(research["ef_slug"], "controle")

    def test_visual_limit_and_query_scaling(self):
        option = Contraindicacao.objects.create(nome="A")
        kind = TipoTratamento.objects.create(nome="Tipo")
        self.product("Excluído").contraindicacoes.add(option)
        params = {"publico": "adultos", "contraindicacao": [option.pk], "ordenar": "prazo", "ordem": "asc"}
        for size in (1, 51):
            for i in range(DetalhesTratamentoResumo.objects.count(), size + 1):
                self.product(f"Produto {i}").tipo_tratamento.add(kind)
            # Página, tipos, IDs, destino, tratamentos, 3 prefetch, faixas e 3 agregações.
            with self.assertNumQueries(12):
                result = get_filtered_treatments(self.c.pk, params)
            with self.assertNumQueries(0):
                data = FilteredTreatmentsSerializer(instance=result).data
            self.assertEqual((data["total"], data["total_filtrado"]), (size + 1, size))
            self.assertEqual(data["limite_inicial"], 50)
            self.assertEqual(len(data["tratamentos"]), size)
            for i, card in enumerate(data["tratamentos"], 1):
                self.assertEqual(card["tipos"], ["Tipo"])
                self.assertEqual((card["posicao"], card["visivel_inicial"]), (i, i <= 50))

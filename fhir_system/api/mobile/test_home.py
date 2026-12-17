from functools import partial
from unittest.mock import patch

from django.urls import path, reverse

from core import public_views_home
from core.models import (
    CondicaoSaude, DetalhesTratamentoResumo, EficaciaPorEvidencia,
    EvidenciasClinicas, PaginaDetalheTratamento, PaginaListaTratamento, TipoEficacia,
)
from core.services import home
from mobile_accounts.local_tests.scope import validate_django

from .tests import BASE, MobileSessionTestCase


# O laboratório não inclui as rotas públicas. Apenas reverse() usa estes padrões.
urlpatterns = [
    path("<slug:condicao_slug>/", public_views_home.home, name="pagina_lista_v2"),
    path("tratamentos-v2/<slug:condicao_slug>/<slug:tratamento_slug>/",
         public_views_home.home, name="pagina_detalhe_tratamento_v2"),
    path("pesquisas-e-artigos-sobre-tratamentos/<slug:condicao_slug>/<slug:tratamento_slug>",
         public_views_home.home, name="pesquisas_tratamento"),
]


# Limitar as rotas públicas ao reverse sem substituir o módulo de settings do executor.
@patch.object(home, "reverse", partial(reverse, urlconf=__name__))
class MobileHomeTests(MobileSessionTestCase):
    def lista(self, condicao, **options):
        options.setdefault("template", "core/lista_tratamentos_v2.html")
        return PaginaListaTratamento.objects.create(condicao_saude=condicao, **options)

    def detalhe(self, tratamento, condicao, *tipos, publicada=True):
        PaginaDetalheTratamento.objects.create(
            tratamento=tratamento, condicao=condicao, publicada=publicada,
        )
        for nome in tipos:
            tipo, _ = TipoEficacia.objects.get_or_create(tipo_eficacia=nome)
            evidencia = EvidenciasClinicas.objects.create(
                tratamento=tratamento, condicao_saude=condicao,
                descricao="Exemplo", numero_participantes=10,
            )
            EficaciaPorEvidencia.objects.create(evidencia=evidencia, tipo_eficacia=tipo)

    def catalogo(self):
        response = self.request_session(self.issue(), "home/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Cache-Control"], "no-store")
        body = response.json()
        data = body.pop("data")
        self.assertEqual(body, {
            "application": "Telix Mobile", "api_version": "v1", "status": "success",
        })
        self.assertEqual(set(data), {"condicoes_home", "tratamentos_home"})
        return data

    def test_empty(self):
        # A conexão pode estar aberta desde a preparação da suíte isolada.
        validate_django()
        self.assertEqual(self.catalogo(), {"condicoes_home": [], "tratamentos_home": []})

    def test_relationships_and_legacy_fields(self):
        b = CondicaoSaude.objects.create(nome="Beta")
        a = CondicaoSaude.objects.create(nome="Alfa")
        self.lista(b)
        self.lista(a)
        self.lista(a)
        t = DetalhesTratamentoResumo.objects.create(
            nome="Exemplo", fabricante="  Laboratório A  ", slug="produto-x",
        )
        outro = DetalhesTratamentoResumo.objects.create(nome=t.nome)
        self.detalhe(t, b, "Cura")
        self.detalhe(t, a, "Cura", "Cura")
        self.detalhe(outro, a, "Controle")
        data = self.catalogo()
        condicoes = data["condicoes_home"]
        tratamentos = data["tratamentos_home"]
        self.assertEqual(condicoes, [
            {"id": c.pk, "slug": c.slug, "nome": c.nome, "url": f"/{c.slug}/"}
            for c in (a, b)
        ])
        for c in condicoes:
            self.assertIs(type(c["id"]), int)
        self.assertEqual(len(tratamentos), 3)
        for item, (produto, condicao) in zip(tratamentos, [(outro, a), (t, a), (t, b)]):
            self.assertIs(type(item["tratamento_id"]), int)
            self.assertIs(type(item["condicao_id"]), int)
            self.assertEqual(
                (item["tratamento_id"], item["tratamento_slug"],
                 item["condicao_id"], item["condicao_slug"]),
                (produto.pk, produto.slug, condicao.pk, condicao.slug),
            )
        self.assertEqual(tratamentos[0]["fabricante"], "")
        self.assertEqual(tratamentos[0]["label"], t.nome)
        self.assertEqual(tratamentos[1]["label"], "Exemplo — Laboratório A")
        self.assertEqual(tratamentos[1]["fabricante"], "Laboratório A")
        self.assertEqual(tratamentos[1]["url"], "/tratamentos-v2/alfa/produto-x/?ef=cura")
        self.assertEqual(tratamentos[1]["url_pesquisas"],
                         "/pesquisas-e-artigos-sobre-tratamentos/alfa/produto-x?ef=cura")

        # A Home web conserva a implementação anterior. Capturar só o contexto.
        with patch.object(public_views_home, "reverse", home.reverse), \
                patch.object(public_views_home, "render") as render:
            public_views_home.home(None)
        original = render.call_args.args[2]
        for key, campos in (
            ("condicoes_home", ("nome", "url")),
            ("tratamentos_home", ("nome", "fabricante", "condicao", "label",
                                   "ef_slug", "url", "url_pesquisas")),
        ):
            self.assertEqual([{k: item[k] for k in campos} for item in data[key]], original[key])

    def test_publication_template_slugs_and_empty_condition(self):
        a, b, c, d = [CondicaoSaude.objects.create(nome=n) for n in "ABCD"]
        self.lista(a)
        self.lista(b, publicada=False)
        self.lista(c, template="core/lista_tratamentos.html")
        self.lista(d)
        CondicaoSaude.objects.filter(pk=d.pk).update(slug=None)
        t = DetalhesTratamentoResumo.objects.create(nome="Teste")
        self.detalhe(t, a, "Cura", publicada=False)
        self.detalhe(t, d, "Cura")
        sem_slug = DetalhesTratamentoResumo.objects.create(nome="Outro")
        self.detalhe(sem_slug, a, "Cura")
        DetalhesTratamentoResumo.objects.filter(pk=sem_slug.pk).update(slug="")
        data = self.catalogo()
        self.assertEqual([item["id"] for item in data["condicoes_home"]], [a.pk])
        self.assertEqual(data["tratamentos_home"], [])

    def test_only_recognized_benefits_for_exact_pair_independent_of_v4(self):
        t = DetalhesTratamentoResumo.objects.create(nome="Teste")
        a, b, c, d = [CondicaoSaude.objects.create(nome=n) for n in "ABCD"]
        self.detalhe(t, a, "Prevenção")
        self.detalhe(t, b, "Desconhecido")
        self.detalhe(t, c)
        self.detalhe(t, d, "Prevenção", "Cura")
        data = self.catalogo()
        self.assertEqual(data["condicoes_home"], [])
        self.assertEqual([(i["condicao_id"], i["ef_slug"]) for i in data["tratamentos_home"]],
                         [(d.pk, "cura")])

    def test_multiple_categories_use_original_selection(self):
        t = DetalhesTratamentoResumo.objects.create(nome="Teste")
        a = CondicaoSaude.objects.create(nome="Alfa")
        self.detalhe(t, a, "Cura", "Controle")
        with patch.object(home, "_primeiro_beneficio", wraps=home._primeiro_beneficio) as first:
            item, = self.catalogo()["tratamentos_home"]
        first.assert_called_once_with(t, a)
        self.assertIn(item["ef_slug"], {"cura", "reducao-persistente-dos-sintomas"})
        for key in ("url", "url_pesquisas"):
            self.assertTrue(item[key].endswith("?ef=" + item["ef_slug"]))

    def test_missing_research_route(self):
        t = DetalhesTratamentoResumo.objects.create(nome="Teste")
        self.detalhe(t, CondicaoSaude.objects.create(nome="Alfa"), "Cura")
        reverse = home.reverse

        def without_research(name, **kwargs):
            if name == "pesquisas_tratamento":
                raise home.NoReverseMatch()
            return reverse(name, **kwargs)

        with patch.object(home, "reverse", side_effect=without_research):
            item, = self.catalogo()["tratamentos_home"]
        self.assertEqual(item["url_pesquisas"], "")

    def test_query_count_for_unambiguous_pairs(self):
        a = CondicaoSaude.objects.create(nome="Alfa")
        self.lista(a)
        for size in range(1, 7):
            t = DetalhesTratamentoResumo.objects.create(nome=f"Teste {size}")
            self.detalhe(t, a, "Cura", "Prevenção")
            if size in (1, 6):
                with self.assertNumQueries(3):
                    data = home.get_home_data()
                self.assertEqual(len(data["tratamentos_home"]), size)

    @patch("api.mobile.views.get_home_data")
    def test_access_checks_precede_catalog(self, service):
        self.assert_error(self.client.get(BASE + "home/"), 401, "invalid_session")
        token = self.issue()
        self.config.maintenance_mode = True
        self.config.save()
        self.assert_error(self.request_session(token, "home/"), 503, "maintenance")
        self.config.maintenance_mode = False
        self.config.save()
        self.user.groups.remove(self.group)
        self.assert_error(self.request_session(token, "home/"), 403, "access_denied")
        service.assert_not_called()

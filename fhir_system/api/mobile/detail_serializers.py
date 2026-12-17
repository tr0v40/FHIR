from urllib.parse import urlsplit

from django.template.defaultfilters import truncatechars
from rest_framework import serializers

from .treatment_serializers import TimeSerializer


class PublicLinkField(serializers.Field):
    def to_representation(self, value):
        if not value or "\\" in value or any(char.isspace() for char in value):
            return None
        try:
            url = urlsplit(value)
            if url.scheme in ("http", "https") and url.hostname and url.username is None:
                return value
        except ValueError:
            pass
        return None


class DetailBenefitSerializer(serializers.Serializer):
    slug = serializers.SlugField()
    nome = serializers.CharField()
    ordem = serializers.IntegerField()
    tem_dados = serializers.BooleanField()
    min = serializers.FloatField(allow_null=True)
    max = serializers.FloatField(allow_null=True)
    min_str = serializers.CharField(allow_null=True)
    max_str = serializers.CharField(allow_null=True)


class EfficacySerializer(serializers.Serializer):
    explicacao = serializers.CharField()
    beneficios = DetailBenefitSerializer(many=True)


class ResultSerializer(serializers.Serializer):
    tipo = serializers.CharField(source="tipo_eficacia.tipo_eficacia")
    percentual = serializers.FloatField(source="percentual_eficacia_calculado")


class EvidenceSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    imagem = serializers.ImageField(source="imagem_estudo", use_url=True, allow_null=True)
    resultados = ResultSerializer(many=True)
    rigor = serializers.IntegerField(source="rigor_da_pesquisa")
    participantes = serializers.IntegerField(source="numero_participantes")
    publicacao = serializers.DateField(source="data_publicacao", format="%m/%Y", allow_null=True)
    paises = serializers.SerializerMethodField()
    referencia = serializers.CharField(source="referencia_bibliografica", allow_null=True)
    link = PublicLinkField(source="link_estudo", allow_null=True)
    resumo = serializers.SerializerMethodField()

    def get_paises(self, obj):
        return [pais.get_nome_display() or pais.nome for pais in obj.paises.all()]

    def get_resumo(self, obj):
        return truncatechars(obj.descricao, 400)


class ResearchSerializer(serializers.Serializer):
    url = serializers.CharField()
    limite_inicial = serializers.IntegerField()
    evidencias = EvidenceSerializer(many=True)


class PopulationSerializer(serializers.Serializer):
    grupo = serializers.CharField()
    nome = serializers.CharField()
    indicado = serializers.CharField()
    motivo = serializers.CharField(allow_null=True)


class SafetyItemSerializer(serializers.Serializer):
    nome = serializers.CharField()
    descricao = serializers.CharField()
    imagem = serializers.ImageField(use_url=True, allow_null=True)


class ReactionSerializer(serializers.Serializer):
    reacao = SafetyItemSerializer(source="reacao_adversa")
    min = serializers.FloatField(source="reacao_min")
    max = serializers.FloatField(source="reacao_max")
    frequencia = serializers.CharField(source="get_grau_comunalidade_display")
    faixa = serializers.SerializerMethodField()

    def get_faixa(self, obj):
        if not (obj.reacao_min and obj.reacao_max):
            return "< 0,01%"
        return f"{obj.reacao_min}% a {obj.reacao_max}%".replace(".", ",")


class CostSerializer(serializers.Serializer):
    valor_brl = serializers.DecimalField(
        source="custo_medicamento", max_digits=10, decimal_places=2,
        coerce_to_string=True, allow_null=True,
    )
    especificacao = serializers.CharField(source="especificacao_do_custo")
    compra = PublicLinkField(source="link_para_compra_de_tratamento", allow_null=True)


class LinksSerializer(serializers.Serializer):
    opiniao_especialista = PublicLinkField(allow_null=True)
    genericos_similares = PublicLinkField(allow_null=True)


class ReviewSummarySerializer(serializers.Serializer):
    total = serializers.IntegerField()
    media = serializers.FloatField()
    estrelas_preenchidas = serializers.IntegerField()


class TreatmentDetailSerializer(serializers.Serializer):
    condicao_id = serializers.IntegerField(source="condicao.pk")
    condicao_slug = serializers.SlugField(source="condicao.slug")
    condicao_nome = serializers.CharField(source="condicao.nome")
    tratamento_id = serializers.IntegerField(source="tratamento.pk")
    tratamento_slug = serializers.SlugField(source="tratamento.slug")
    nome = serializers.CharField(source="tratamento.nome")
    fabricante = serializers.CharField(source="tratamento.fabricante")
    principio_ativo = serializers.CharField(source="tratamento.principio_ativo")
    tipos = serializers.SlugRelatedField(
        source="tratamento.tipo_tratamento", many=True, read_only=True, slug_field="nome",
    )
    descricao = serializers.CharField()
    imagem = serializers.ImageField(source="tratamento.imagem_detalhes", use_url=True, allow_null=True)
    ef_solicitado = serializers.CharField(allow_null=True)
    ef_slug = serializers.SlugField(allow_null=True)
    eficacia = EfficacySerializer()
    pesquisas = ResearchSerializer()
    prazo = TimeSerializer(allow_null=True)
    quando_usar = serializers.CharField(source="tratamento.quando_usar")
    seguranca = PopulationSerializer(many=True)
    contraindicacoes = SafetyItemSerializer(source="tratamento.contraindicacoes", many=True)
    custo = CostSerializer(source="tratamento")
    links = LinksSerializer(source="tratamento")
    alertas = serializers.CharField(source="tratamento.alertas", allow_null=True)
    reacoes_adversas = ReactionSerializer(many=True)
    avaliacoes = ReviewSummarySerializer()

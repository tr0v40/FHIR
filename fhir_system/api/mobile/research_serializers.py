from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.template.defaultfilters import truncatechars
from rest_framework import serializers

from .detail_serializers import EvidenceSerializer, PublicLinkField, ResultSerializer


class StudyLinkField(PublicLinkField):
    validate_url = URLValidator(schemes=["http", "https"])

    def to_representation(self, value):
        url = super().to_representation(value)
        if not url:
            return None
        try:
            self.validate_url(url)
        except ValidationError:
            return None
        return url


class ResearchTypeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    slug = serializers.SlugField(allow_null=True, allow_blank=True)
    nome = serializers.CharField(source="tipo_eficacia")


class StudyResultSerializer(ResultSerializer):
    tipo_id = serializers.IntegerField(source="tipo_eficacia_id")
    participantes_iniciaram_tratamento = serializers.IntegerField()
    participantes_com_beneficio = serializers.IntegerField()


class StudySerializer(EvidenceSerializer):
    autores = serializers.CharField(allow_blank=True, allow_null=True)
    link = StudyLinkField(source="link_estudo", allow_null=True)
    resultados = StudyResultSerializer(many=True)

    def get_resumo(self, obj):
        # A página de pesquisas usa 200 caracteres, a seção da V2 usa 400.
        return truncatechars(obj.descricao, 200)


class TreatmentResearchSerializer(serializers.Serializer):
    condicao_id = serializers.IntegerField(source="condicao.pk")
    condicao_slug = serializers.SlugField(source="condicao.slug")
    condicao_nome = serializers.CharField(source="condicao.nome")
    tratamento_id = serializers.IntegerField(source="tratamento.pk")
    tratamento_slug = serializers.SlugField(source="tratamento.slug")
    nome = serializers.CharField(source="tratamento.nome")
    ef_slug = serializers.CharField(allow_null=True)
    ef_aplicado = serializers.SlugField(allow_null=True)
    tipos_eficacia = ResearchTypeSerializer(many=True)
    evidencias = StudySerializer(many=True)
    url_detalhes = serializers.CharField()

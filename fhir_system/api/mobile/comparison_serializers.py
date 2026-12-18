"""Contratos da comparação. Cada coluna corresponde à posição solicitada."""

from rest_framework import serializers

from .treatment_serializers import ConditionSerializer, TimeSerializer


class CatalogQuerySerializer(serializers.Serializer):
    def to_internal_value(self, data):
        if set(data).difference(self.fields):
            raise serializers.ValidationError({"parametros": ["Parâmetro desconhecido."]})
        params = {}
        for key, values in data.lists():
            if len(values) != 1:
                raise serializers.ValidationError({key: ["Informe apenas um ID."]})
            value = values[0]
            if len(value) > 19 or not value.isascii() or not value.isdigit():
                raise serializers.ValidationError({key: ["ID inválido."]})
            params[key] = value
        return super().to_internal_value(params)


class ComparisonQuerySerializer(CatalogQuerySerializer):
    tratamento_1 = serializers.IntegerField(min_value=1, max_value=2**63 - 1)
    tratamento_2 = serializers.IntegerField(min_value=1, max_value=2**63 - 1)

    def validate(self, attrs):
        if attrs["tratamento_1"] == attrs["tratamento_2"]:
            raise serializers.ValidationError({"tratamento_2": ["Escolha tratamentos distintos."]})
        return attrs


class IdentitySerializer(serializers.Serializer):
    tratamento_id = serializers.IntegerField()
    tratamento_slug = serializers.SlugField()
    condicao_id = serializers.IntegerField()
    condicao_slug = serializers.SlugField()
    nome = serializers.CharField()
    fabricante = serializers.CharField()
    principio_ativo = serializers.CharField()
    imagem = serializers.CharField(allow_null=True)


class ComparisonCatalogSerializer(serializers.Serializer):
    condicao = ConditionSerializer()
    total = serializers.IntegerField()
    tratamentos = IdentitySerializer(many=True)


class EfficacySerializer(serializers.Serializer):
    id = serializers.CharField()
    nome = serializers.CharField()
    ordem = serializers.IntegerField()
    disponivel = serializers.BooleanField()
    min = serializers.FloatField(allow_null=True)
    max = serializers.FloatField(allow_null=True)
    min_str = serializers.CharField(allow_null=True)
    max_str = serializers.CharField(allow_null=True)
    fora_da_faixa = serializers.BooleanField()


class EvidenceSerializer(serializers.Serializer):
    quantidade_artigos = serializers.IntegerField()
    quantidade_participantes = serializers.IntegerField(allow_null=True)
    rigor_maximo = serializers.IntegerField(allow_null=True)


class CostSerializer(serializers.Serializer):
    valor_brl = serializers.DecimalField(
        max_digits=10, decimal_places=2, coerce_to_string=True, allow_null=True,
    )
    formatado = serializers.CharField(allow_null=True)
    especificacao = serializers.CharField()


class ColumnSerializer(IdentitySerializer):
    url_detalhes = serializers.CharField()
    url_pesquisas = serializers.CharField()
    prazo = TimeSerializer()
    eficacia = EfficacySerializer(many=True)
    evidencias = EvidenceSerializer()
    seguranca = serializers.DictField(child=serializers.BooleanField(allow_null=True))
    contraindicacoes = serializers.ListField(child=serializers.CharField())
    custo = CostSerializer()


class RestrictionSerializer(serializers.Serializer):
    nome = serializers.CharField()
    registrada_1 = serializers.BooleanField()
    registrada_2 = serializers.BooleanField()


class FrequencySerializer(serializers.Serializer):
    min = serializers.FloatField(allow_null=True)
    max = serializers.FloatField(allow_null=True)
    texto = serializers.CharField(allow_null=True)


class ReactionSerializer(serializers.Serializer):
    reacao_id = serializers.IntegerField(allow_null=True)
    nome = serializers.CharField()
    tratamento_1 = FrequencySerializer(allow_null=True)
    tratamento_2 = FrequencySerializer(allow_null=True)


class ReactionGroupSerializer(serializers.Serializer):
    grau = serializers.CharField()
    reacoes = ReactionSerializer(many=True)


class ComparisonSerializer(serializers.Serializer):
    condicao = ConditionSerializer()
    tratamentos = ColumnSerializer(many=True)
    contraindicacoes = RestrictionSerializer(many=True)
    reacoes_adversas = ReactionGroupSerializer(many=True)

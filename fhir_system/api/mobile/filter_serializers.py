"""Contrato da lista unificada. Opções limitadas aos controles de FiltrosDinamicos."""

from rest_framework import serializers

from .treatment_serializers import BenefitSerializer, ConditionSerializer, TreatmentCardSerializer


PUBLICOS = {
    "todos": "Todos", "criancas": "Crianças", "adolescentes": "Adolescentes",
    "adultos": "Adultos", "idosos": "Idosos", "lactantes": "Lactantes", "gravidez": "Gravidez",
}
CRITERIOS = {
    "nenhuma": "Nenhuma", "eficacia": "Eficácia", "risco": "Risco",
    "prazo": "Prazo para efeito", "custo": "Preço",
}
ORDENS = {"desc": "Maior para menor", "asc": "Menor para maior"}


class FilterQuerySerializer(serializers.Serializer):
    publico = serializers.ChoiceField(choices=PUBLICOS, default="todos")
    ordenar = serializers.ChoiceField(choices=CRITERIOS, default="nenhuma")
    ordem = serializers.ChoiceField(choices=ORDENS, default="desc")
    contraindicacao = serializers.ListField(
        child=serializers.IntegerField(min_value=1, max_value=2**63 - 1), default=list,
    )

    def to_internal_value(self, data):
        # QueryDict descartaria valores repetidos em parâmetros escalares.
        if set(data).difference(self.fields):
            raise serializers.ValidationError({"parametros": ["Parâmetro desconhecido."]})
        params = {}
        for key, values in data.lists():
            unique = list(dict.fromkeys(v.strip() for v in values if v.strip()))
            if not unique:
                continue
            if key == "contraindicacao":
                if any(len(v) > 19 or not v.isascii() or not v.isdigit() for v in unique):
                    raise serializers.ValidationError({key: ["ID inválido."]})
                params[key] = list(dict.fromkeys(int(v) for v in unique))
            elif len(unique) == 1:
                params[key] = unique[0]
            else:
                raise serializers.ValidationError({key: ["Escolha apenas uma opção."]})
        return super().to_internal_value(params)


class ContraindicationOptionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField()


class FilterOptionsSerializer(serializers.Serializer):
    publico = serializers.DictField(child=serializers.CharField())
    ordenar = serializers.DictField(child=serializers.CharField())
    ordem = serializers.DictField(child=serializers.CharField())
    contraindicacoes = ContraindicationOptionSerializer(many=True)


class BenefitPairSerializer(serializers.Serializer):
    bom = BenefitSerializer(allow_null=True)
    otimo = BenefitSerializer(allow_null=True)


class EfficacyGroupsSerializer(serializers.Serializer):
    melhora_duradoura = BenefitPairSerializer()
    crise = BenefitPairSerializer()


class UnifiedCardSerializer(TreatmentCardSerializer):
    # As faixas ficam nos dois quadros, em vez de um cartão por grupo.
    bom = None
    otimo = None
    url = None
    eficacias = EfficacyGroupsSerializer()
    url_detalhes = serializers.CharField(allow_null=True)
    url_pesquisas = serializers.CharField(allow_null=True)


class FilteredTreatmentsSerializer(serializers.Serializer):
    condicao = ConditionSerializer()
    opcoes = FilterOptionsSerializer()
    aplicados = FilterQuerySerializer()
    total = serializers.IntegerField()
    total_filtrado = serializers.IntegerField()
    limite_inicial = serializers.IntegerField()
    tratamentos = UnifiedCardSerializer(many=True)

from rest_framework import serializers


class ConditionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    slug = serializers.SlugField()
    nome = serializers.CharField()


class BenefitSerializer(serializers.Serializer):
    beneficio_slug = serializers.SlugField()
    min = serializers.FloatField()
    max = serializers.FloatField()
    min_str = serializers.CharField()
    max_str = serializers.CharField()


class TimeSerializer(serializers.Serializer):
    min = serializers.IntegerField(allow_null=True)
    max = serializers.IntegerField(allow_null=True)
    unidade = serializers.CharField()
    texto = serializers.CharField()


class TreatmentCardSerializer(serializers.Serializer):
    tratamento_id = serializers.IntegerField()
    tratamento_slug = serializers.CharField(source="obj.slug", allow_null=True, allow_blank=True)
    condicao_id = serializers.IntegerField(source="condicao.pk")
    condicao_slug = serializers.SlugField(source="condicao.slug")
    nome = serializers.CharField(source="obj.nome")
    fabricante = serializers.CharField(source="obj.fabricante", allow_blank=True)
    tipos = serializers.SlugRelatedField(
        source="obj.tipo_tratamento", many=True, read_only=True, slug_field="nome",
    )
    imagem = serializers.ImageField(source="obj.imagem", use_url=True, allow_null=True)
    principio_ativo = serializers.CharField(source="obj.principio_ativo", allow_blank=True)
    descricao = serializers.CharField(source="descricao_lista", allow_blank=True)
    bom = BenefitSerializer(allow_null=True)
    otimo = BenefitSerializer(allow_null=True)
    participantes = serializers.IntegerField(source="participantes_v4", allow_null=True)
    rigor = serializers.IntegerField(source="rigor_v4", allow_null=True)
    contraindicacoes = serializers.IntegerField()
    reacoes_adversas = serializers.IntegerField()
    risco_percentual = serializers.DecimalField(
        source="risco_v4", max_digits=5, decimal_places=2, allow_null=True, coerce_to_string=True,
    )
    custo_brl = serializers.DecimalField(
        source="obj.custo_medicamento", max_digits=10, decimal_places=2,
        allow_null=True, coerce_to_string=True,
    )
    prazo = TimeSerializer(allow_null=True)
    posicao = serializers.IntegerField(source="posicao_global_v4")
    visivel_inicial = serializers.BooleanField(source="visivel_inicial_v4")
    ef_slug = serializers.SlugField()
    url = serializers.CharField(allow_null=True)


class FilterActionSerializer(serializers.Serializer):
    parametro = serializers.CharField()
    valor = serializers.CharField()
    url = serializers.CharField()


class TreatmentGroupSerializer(serializers.Serializer):
    slug = serializers.SlugField()
    nome = serializers.CharField()
    total = serializers.IntegerField()
    acoes = FilterActionSerializer(many=True)
    tratamentos = TreatmentCardSerializer(source="itens", many=True)


class TreatmentListSerializer(serializers.Serializer):
    condicao = ConditionSerializer()
    titulo = serializers.CharField()
    introducao = serializers.CharField()
    grupos = TreatmentGroupSerializer(many=True)
    total = serializers.IntegerField()
    limite_inicial = serializers.IntegerField()
    url_filtros = serializers.CharField()

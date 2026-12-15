from rest_framework import serializers


class MobileCondicaoSerializer(serializers.Serializer):

    nome = serializers.CharField()
    url = serializers.CharField()


class MobileTratamentoSerializer(serializers.Serializer):

    nome = serializers.CharField()

    fabricante = serializers.CharField(
        allow_blank=True
    )

    condicao = serializers.CharField()

    label = serializers.CharField()

    ef_slug = serializers.CharField()

    url = serializers.CharField()

    url_pesquisas = serializers.CharField(
        allow_blank=True
    )


class MobileHomeSerializer(serializers.Serializer):

    condicoes_home = MobileCondicaoSerializer(
        many=True
    )

    tratamentos_home = MobileTratamentoSerializer(
        many=True
    )

class MobileLoginSerializer(serializers.Serializer):

    username = serializers.CharField(
        max_length=150
    )

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False
    )


class MobileUserSerializer(serializers.Serializer):

    id = serializers.IntegerField()

    username = serializers.CharField()

    first_name = serializers.CharField(
        allow_blank=True
    )

    last_name = serializers.CharField(
        allow_blank=True
    )
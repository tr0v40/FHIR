from django.core.validators import validate_email
from rest_framework import serializers


class MobileCondicaoSerializer(serializers.Serializer):

    id = serializers.IntegerField()
    slug = serializers.SlugField()
    nome = serializers.CharField()
    url = serializers.CharField()


class MobileTratamentoSerializer(serializers.Serializer):

    tratamento_id = serializers.IntegerField()
    tratamento_slug = serializers.SlugField()
    condicao_id = serializers.IntegerField()
    condicao_slug = serializers.SlugField()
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
        max_length=254
    )

    def validate_username(self, value):
        if len(value) > 150:
            validate_email(value)
        return value

    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False
    )

    device_id = serializers.CharField(
        max_length=128,
        required=False,
        write_only=True,
    )


class MobileUserSerializer(serializers.Serializer):

    id = serializers.IntegerField()

    username = serializers.SerializerMethodField()

    def get_username(self, obj):
        profile = getattr(obj, "mobile_profile", None)
        return profile.mobile_email if profile and profile.mobile_only else obj.username

    first_name = serializers.CharField(
        allow_blank=True
    )

    last_name = serializers.CharField(
        allow_blank=True
    )

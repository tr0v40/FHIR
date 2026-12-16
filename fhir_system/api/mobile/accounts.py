from django.views.decorators.debug import sensitive_variables
from rest_framework import serializers
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from mobile_accounts import lifecycle
from .views import MobileAPIView


class EmailInput(serializers.Serializer):
    email = serializers.EmailField(max_length=254)

    def validate_email(self, value):
        email = value.casefold()
        if len(email) > 254:
            raise serializers.ValidationError("Endereço inválido.")
        return email

    def to_internal_value(self, data):
        if isinstance(data, dict):
            if data.keys() - self.fields.keys():
                raise serializers.ValidationError({"detail": "Campos não permitidos."})
            for name, value in data.items():
                expected = bool if isinstance(self.fields[name], serializers.BooleanField) else str
                if not isinstance(value, expected):
                    raise serializers.ValidationError({name: "Tipo inválido."})
        return super().to_internal_value(data)


class RegisterInput(EmailInput):
    full_name = serializers.CharField(max_length=150)
    phone = serializers.RegexField(r"^\+[1-9][0-9]{7,14}$", max_length=16)
    password = serializers.CharField(write_only=True, trim_whitespace=False, min_length=8, max_length=128)
    password_confirm = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)
    terms_accepted = serializers.BooleanField()
    terms_version = serializers.RegexField(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,29}$")
    privacy_acknowledged = serializers.BooleanField()
    privacy_version = serializers.RegexField(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,29}$")
    email_marketing_opt_in = serializers.BooleanField(default=False)
    whatsapp_marketing_opt_in = serializers.BooleanField(default=False)

    def validate_full_name(self, value):
        value = " ".join(value.split())
        if not any(char.isalpha() for char in value):
            raise serializers.ValidationError("Nome inválido.")
        return value

    def validate(self, attrs):
        if attrs.pop("password_confirm") != attrs["password"]:
            raise serializers.ValidationError({"password_confirm": "As senhas não coincidem."})
        return attrs


class ConfirmInput(EmailInput):
    token = serializers.CharField(write_only=True, max_length=128)


class ResetInput(ConfirmInput):
    new_password = serializers.CharField(
        write_only=True, trim_whitespace=False, min_length=8, max_length=128
    )
    new_password_confirm = serializers.CharField(write_only=True, trim_whitespace=False, max_length=128)

    def validate(self, attrs):
        if attrs.pop("new_password_confirm") != attrs["new_password"]:
            raise serializers.ValidationError({"new_password_confirm": "As senhas não coincidem."})
        return attrs


class AccountAPIView(MobileAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    parser_classes = [JSONParser]
    input_class = EmailInput
    purpose = None
    confirmed_message = None

    @sensitive_variables()
    def post(self, request):
        serializer = self.input_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = {**serializer.validated_data, "remote_addr": request.META.get("REMOTE_ADDR", "")}
        if self.confirmed_message:
            lifecycle.redeem(purpose=self.purpose, **data)
            return Response({"status": "success", "message": self.confirmed_message})
        if self.purpose:
            lifecycle.request_token(purpose=self.purpose, **data)
        else:
            lifecycle.register(**data)
        return Response({
            "status": "success",
            "message": "Se a solicitação for elegível, enviaremos instruções por e-mail.",
        }, status=202)


class RegisterAPIView(AccountAPIView):
    input_class = RegisterInput


class ConfirmEmailAPIView(AccountAPIView):
    input_class = ConfirmInput
    purpose = lifecycle.Purpose.VERIFY
    confirmed_message = "E-mail confirmado."


class ResendEmailAPIView(AccountAPIView):
    purpose = lifecycle.Purpose.VERIFY


class RequestResetAPIView(AccountAPIView):
    purpose = lifecycle.Purpose.RESET


class ConfirmResetAPIView(AccountAPIView):
    input_class = ResetInput
    purpose = lifecycle.Purpose.RESET
    confirmed_message = "Senha mobile alterada."

from django.contrib.auth import authenticate

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework.authentication import TokenAuthentication
from rest_framework.authtoken.models import Token

from core.services.home import get_home_data

from .permissions import MobileAccessPermission

from .serializers import (
    MobileHomeSerializer,
    MobileLoginSerializer,
    MobileUserSerializer,
)


# =========================================================
# HEALTH CHECK
# =========================================================

class MobileHealthCheckAPIView(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):

        return Response({
            "application": "Telix Mobile",
            "api_version": "v1",
            "status": "online",
            "message": "API Mobile funcionando"
        })


# =========================================================
# LOGIN
# =========================================================

class MobileLoginAPIView(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):

        serializer = MobileLoginSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        username = serializer.validated_data["username"]
        password = serializer.validated_data["password"]

        user = authenticate(
            request=request,
            username=username,
            password=password
        )

        if user is None or not user.is_active:

            return Response(
                {
                    "status": "error",
                    "message": "Usuário ou senha inválidos."
                },
                status=status.HTTP_401_UNAUTHORIZED
            )

        autorizado = user.groups.filter(
            name="TELIX_MOBILE_ACCESS"
        ).exists()

        if not autorizado:

            return Response(
                {
                    "status": "error",
                    "message": "Usuário sem acesso ao Telix Mobile."
                },
                status=status.HTTP_403_FORBIDDEN
            )

        token, _ = Token.objects.get_or_create(
            user=user
        )

        return Response(
            {
                "status": "success",
                "token": token.key,
                "token_type": "Token",
                "user": MobileUserSerializer(user).data
            },
            status=status.HTTP_200_OK,
            headers={"Cache-Control": "no-store"}
        )


# =========================================================
# LOGOUT
# =========================================================

class MobileLogoutAPIView(APIView):

    authentication_classes = [
        TokenAuthentication
    ]

    permission_classes = [
        MobileAccessPermission
    ]

    def post(self, request):

        request.auth.delete()

        return Response({
            "status": "success",
            "message": "Logout realizado com sucesso."
        })


# =========================================================
# USUARIO AUTENTICADO
# =========================================================

class MobileMeAPIView(APIView):

    authentication_classes = [
        TokenAuthentication
    ]

    permission_classes = [
        MobileAccessPermission
    ]

    def get(self, request):

        return Response({
            "status": "success",
            "user": MobileUserSerializer(
                request.user
            ).data
        })


# =========================================================
# HOME
# =========================================================

class MobileHomeAPIView(APIView):

    authentication_classes = [
        TokenAuthentication
    ]

    permission_classes = [
        MobileAccessPermission
    ]

    def get(self, request):

        dados = get_home_data()

        serializer = MobileHomeSerializer(
            instance=dados
        )

        return Response({
            "application": "Telix Mobile",
            "api_version": "v1",
            "status": "success",
            "data": serializer.data
        })
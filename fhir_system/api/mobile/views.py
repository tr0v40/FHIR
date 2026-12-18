from django.views.decorators.debug import sensitive_variables
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from core.services.home import get_home_data
from mobile_accounts.services import MobileAccessError, access_settings, login, revoke_session

from .authentication import MobileLogoutAuthentication, MobileSessionAuthentication
from .comparison import get_comparison, get_comparison_catalog
from .comparison_serializers import (
    CatalogQuerySerializer, ComparisonCatalogSerializer, ComparisonQuerySerializer,
    ComparisonSerializer,
)
from .detail_serializers import TreatmentDetailSerializer
from .errors import mobile_exception_handler
from .filter_serializers import FilteredTreatmentsSerializer, FilterQuerySerializer
from .filtered_treatments import get_filtered_treatments
from .permissions import MobileAccessPermission
from .research import get_research
from .research_serializers import TreatmentResearchSerializer
from .treatment_detail import get_treatment_detail
from .treatment_serializers import TreatmentListSerializer
from .treatments import get_treatments
from .serializers import (
    MobileHomeSerializer,
    MobileLoginSerializer,
    MobileUserSerializer,
)


class MobileAPIView(APIView):
    authentication_classes = [MobileSessionAuthentication]
    permission_classes = [MobileAccessPermission]
    renderer_classes = [JSONRenderer]

    def get_exception_handler(self):
        return mobile_exception_handler

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response["Cache-Control"] = "no-store"
        return response


class MobileComparisonCatalogAPIView(MobileAPIView):
    def get(self, request, condicao_id):
        CatalogQuerySerializer(data=request.query_params).is_valid(raise_exception=True)
        data = get_comparison_catalog(condicao_id)
        return Response({
            "application": "Telix Mobile",
            "api_version": "v1",
            "status": "success",
            "data": ComparisonCatalogSerializer(instance=data).data,
        })


class MobileComparisonAPIView(MobileAPIView):
    def get(self, request, condicao_id):
        params = ComparisonQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        data = get_comparison(condicao_id, **params.validated_data)
        return Response({
            "application": "Telix Mobile",
            "api_version": "v1",
            "status": "success",
            "data": ComparisonSerializer(instance=data).data,
        })


class MobileTreatmentListAPIView(MobileAPIView):
    def get(self, request, condicao_id):
        data = get_treatments(condicao_id)
        return Response({
            "application": "Telix Mobile",
            "api_version": "v1",
            "status": "success",
            "data": TreatmentListSerializer(instance=data).data,
        })


class MobileFilteredTreatmentsAPIView(MobileAPIView):
    def get(self, request, condicao_id):
        params = FilterQuerySerializer(data=request.query_params)
        params.is_valid(raise_exception=True)
        data = get_filtered_treatments(condicao_id, params.validated_data)
        return Response({
            "application": "Telix Mobile",
            "api_version": "v1",
            "status": "success",
            "data": FilteredTreatmentsSerializer(instance=data).data,
        })


class MobileTreatmentDetailAPIView(MobileAPIView):
    def get(self, request, condicao_id, tratamento_id):
        data = get_treatment_detail(condicao_id, tratamento_id, request.query_params.get("ef"))
        return Response({
            "application": "Telix Mobile",
            "api_version": "v1",
            "status": "success",
            "data": TreatmentDetailSerializer(instance=data).data,
        })


class MobileResearchAPIView(MobileAPIView):
    def get(self, request, condicao_id, tratamento_id):
        data = get_research(condicao_id, tratamento_id, request.query_params.get("ef"))
        return Response({
            "application": "Telix Mobile",
            "api_version": "v1",
            "status": "success",
            "data": TreatmentResearchSerializer(instance=data).data,
        })


class MobileSettingsAPIView(MobileAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        config = access_settings()
        if config is None:
            raise MobileAccessError("access_unavailable")
        registration = (
            config.registration_enabled
            and not config.maintenance_mode
            and config.access_mode != config.AccessMode.RESTRICTED
        )
        return Response({
            "status": "success",
            "data": {
                "registration_enabled": registration,
                "approval_required": (
                    registration and config.access_mode == config.AccessMode.APPROVAL_REQUIRED
                ),
                "biometric_enabled": config.biometric_enabled and not config.maintenance_mode,
                "maintenance_mode": config.maintenance_mode,
            },
        })


class MobileHealthCheckAPIView(MobileAPIView):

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

class MobileLoginAPIView(MobileAPIView):

    authentication_classes = []
    permission_classes = [AllowAny]

    @sensitive_variables("serializer", "token")
    def post(self, request):

        serializer = MobileLoginSerializer(
            data=request.data
        )

        serializer.is_valid(
            raise_exception=True
        )

        user, token = login(
            remote_addr=request.META.get("REMOTE_ADDR", ""),
            **serializer.validated_data,
        )

        return Response(
            {
                "status": "success",
                "token": token,
                "token_type": "Token",
                "user": MobileUserSerializer(user).data
            }
        )


# =========================================================
# LOGOUT
# =========================================================

class MobileLogoutAPIView(MobileAPIView):

    authentication_classes = [MobileLogoutAuthentication]

    def post(self, request):

        revoke_session(request.auth)

        return Response({
            "status": "success",
            "message": "Logout realizado com sucesso."
        })


# =========================================================
# USUARIO AUTENTICADO
# =========================================================

class MobileMeAPIView(MobileAPIView):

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

class MobileHomeAPIView(MobileAPIView):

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

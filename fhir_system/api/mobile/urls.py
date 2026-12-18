from django.urls import path

from .accounts import (
    ConfirmEmailAPIView,
    ConfirmResetAPIView,
    RegisterAPIView,
    RequestResetAPIView,
    ResendEmailAPIView,
)
from .views import (
    MobileComparisonAPIView,
    MobileComparisonCatalogAPIView,
    MobileHealthCheckAPIView,
    MobileFilteredTreatmentsAPIView,
    MobileHomeAPIView,
    MobileLoginAPIView,
    MobileLogoutAPIView,
    MobileMeAPIView,
    MobileResearchAPIView,
    MobileSettingsAPIView,
    MobileTreatmentDetailAPIView,
    MobileTreatmentListAPIView,
)


urlpatterns = [
    path(
        "conditions/<int:condicao_id>/comparison/treatments/",
        MobileComparisonCatalogAPIView.as_view(),
        name="mobile-comparison-catalog",
    ),
    path(
        "conditions/<int:condicao_id>/comparison/",
        MobileComparisonAPIView.as_view(),
        name="mobile-comparison",
    ),
    path(
        "conditions/<int:condicao_id>/treatments/",
        MobileTreatmentListAPIView.as_view(),
        name="mobile-condition-treatments",
    ),
    path(
        "conditions/<int:condicao_id>/treatments/filtered/",
        MobileFilteredTreatmentsAPIView.as_view(),
        name="mobile-filtered-treatments",
    ),
    path(
        "conditions/<int:condicao_id>/treatments/<int:tratamento_id>/",
        MobileTreatmentDetailAPIView.as_view(),
        name="mobile-treatment-detail",
    ),
    path(
        "conditions/<int:condicao_id>/treatments/<int:tratamento_id>/research/",
        MobileResearchAPIView.as_view(),
        name="mobile-treatment-research",
    ),

    path("auth/register/", RegisterAPIView.as_view(), name="mobile-register"),
    path("auth/email/confirm/", ConfirmEmailAPIView.as_view(), name="mobile-confirm-email"),
    path("auth/email/resend/", ResendEmailAPIView.as_view(), name="mobile-resend-email"),
    path("auth/password/reset/request/", RequestResetAPIView.as_view(), name="mobile-reset-request"),
    path("auth/password/reset/confirm/", ConfirmResetAPIView.as_view(), name="mobile-reset-confirm"),

    path(
        "health/",
        MobileHealthCheckAPIView.as_view(),
        name="mobile-health"
    ),

    path(
        "settings/",
        MobileSettingsAPIView.as_view(),
        name="mobile-settings",
    ),

    path(
        "auth/login/",
        MobileLoginAPIView.as_view(),
        name="mobile-login"
    ),

    path(
        "auth/logout/",
        MobileLogoutAPIView.as_view(),
        name="mobile-logout"
    ),

    path(
        "auth/me/",
        MobileMeAPIView.as_view(),
        name="mobile-me"
    ),

    path(
        "home/",
        MobileHomeAPIView.as_view(),
        name="mobile-home"
    ),

]

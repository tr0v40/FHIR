from django.urls import path

from .views import (
    MobileHealthCheckAPIView,
    MobileHomeAPIView,
    MobileLoginAPIView,
    MobileLogoutAPIView,
    MobileMeAPIView,
)


urlpatterns = [

    path(
        "health/",
        MobileHealthCheckAPIView.as_view(),
        name="mobile-health"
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
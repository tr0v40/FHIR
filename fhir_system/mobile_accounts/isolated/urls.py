"""Rotas carregadas apenas pelo laboratório."""

from django.contrib import admin
from django.contrib.auth import admin as auth_admin  # noqa: F401
from django.urls import include, path

from mobile_accounts import admin as mobile_admin  # noqa: F401


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/mobile/v1/", include("api.mobile.urls")),
    path("api/integracoes/", include("api.urls_integracoes")),
]

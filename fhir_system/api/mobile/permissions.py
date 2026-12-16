from rest_framework.permissions import BasePermission

from mobile_accounts.models import MobileSession

from .authentication import MobileSessionAuthentication


class MobileAccessPermission(BasePermission):

    message = "Usuário sem autorização para acessar o Telix Mobile."

    def has_permission(self, request, view):

        # A autorização é revalidada pelo serviço a cada autenticação mobile.
        return (
            isinstance(request.successful_authenticator, MobileSessionAuthentication)
            and isinstance(request.auth, MobileSession)
            and request.user.is_authenticated
        )

from django.views.decorators.debug import sensitive_variables
from rest_framework.authentication import BaseAuthentication

from mobile_accounts.services import MobileAccessError, authenticate_session


class MobileSessionAuthentication(BaseAuthentication):
    logout = False

    def authenticate_header(self, request):
        return "Token"

    @sensitive_variables("parts")
    def authenticate(self, request):
        parts = request.headers.get("Authorization", "").split()
        if not parts:
            return None
        if len(parts) != 2 or parts[0].lower() != "token":
            raise MobileAccessError("invalid_session")
        return authenticate_session(parts[1], logout=self.logout)


class MobileLogoutAuthentication(MobileSessionAuthentication):
    logout = True

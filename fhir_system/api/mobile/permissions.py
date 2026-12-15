from rest_framework.permissions import BasePermission


class MobileAccessPermission(BasePermission):

    message = "Usuário sem autorização para acessar o Telix Mobile."

    def has_permission(self, request, view):

        user = request.user

        if not user or not user.is_authenticated:
            return False

        if not user.is_active:
            return False

        return user.groups.filter(
            name="TELIX_MOBILE_ACCESS"
        ).exists()
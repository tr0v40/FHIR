import logging

from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

from mobile_accounts.services import MobileAccessError
from mobile_accounts.throttling import LoginThrottled


logger = logging.getLogger(__name__)

ACCESS_ERRORS = {
    "registration_disabled": (403, "Cadastro indisponível."),
    "invalid_challenge": (400, "Token inválido ou expirado."),
    "invalid_consent": (400, "Confirme os termos de uso e a política de privacidade."),
    "weak_password": (400, "A senha não atende aos requisitos de segurança."),
    "invalid_credentials": (401, "Usuário ou senha inválidos."),
    "invalid_session": (401, "Sessão inválida ou expirada."),
    "access_denied": (403, "Usuário sem acesso ao Telix Mobile."),
    "maintenance": (503, "Telix Mobile em manutenção."),
    "access_unavailable": (503, "Acesso ao Telix Mobile indisponível."),
}

HTTP_ERRORS = {
    400: ("invalid_request", "Dados inválidos."),
    401: ("invalid_session", "Sessão inválida ou expirada."),
    403: ("access_denied", "Usuário sem acesso ao Telix Mobile."),
    404: ("not_found", "Recurso não encontrado."),
    405: ("method_not_allowed", "Método não permitido."),
    406: ("not_acceptable", "Formato de resposta não disponível."),
    415: ("unsupported_media_type", "Formato de entrada não suportado."),
    429: ("too_many_attempts", "Muitas tentativas. Tente novamente mais tarde."),
}


def mobile_exception_handler(exc, context):
    if isinstance(exc, MobileAccessError):
        code = exc.code
        status, message = ACCESS_ERRORS[code]
        response = Response(status=status)
    elif isinstance(exc, LoginThrottled):
        code, message = HTTP_ERRORS[429]
        response = Response(status=429, headers={"Retry-After": str(exc.wait)})
    else:
        response = exception_handler(exc, context)
        if response is None:
            logger.error("Falha interna na API mobile (%s).", type(exc).__name__)
            response = Response(status=500)
        code, message = HTTP_ERRORS.get(
            response.status_code, ("internal_error", "Erro interno no Telix Mobile.")
        )

    data = {"status": "error", "code": code, "message": message, "detail": message}
    if isinstance(exc, ValidationError):
        data["errors"] = response.data
    if response.status_code == 401:
        response["WWW-Authenticate"] = "Token"
    response.data = data
    return response

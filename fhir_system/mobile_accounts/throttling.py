from datetime import timedelta
from math import ceil

from django.db import transaction
from django.utils import timezone

from .models import MobileLoginWindow, mobile_digest


LOGIN_WINDOW = timedelta(minutes=15)
ACCOUNT_LIMIT = 5
ADDRESS_LIMIT = 100


class LoginThrottled(Exception):
    def __init__(self, wait):
        self.wait = wait


@transaction.atomic
def _reserve(key, limit):
    # Uma linha por chave, compartilhada por todos os processos da API.
    now = timezone.now()
    window, _ = MobileLoginWindow.objects.select_for_update().get_or_create(
        pk=key, defaults={"expires_at": now + LOGIN_WINDOW}
    )
    if window.expires_at <= now:
        window.attempts = 0
        window.expires_at = now + LOGIN_WINDOW
    if window.attempts >= limit:
        raise LoginThrottled(ceil((window.expires_at - now).total_seconds()))
    window.attempts += 1
    window.save(update_fields=["attempts", "expires_at"])
    return window


def reserve_login(username, remote_addr):
    # Não confiar em X-Forwarded-For enviado pelo cliente.
    _reserve(mobile_digest("address", remote_addr), ADDRESS_LIMIT)
    account = _reserve(mobile_digest("username", username.casefold()), ACCOUNT_LIMIT)
    _purge_expired(account)
    return account


def reserve_action(action, email, remote_addr, *, limit):
    # Contabilizar também pedidos para endereços desconhecidos e contas legadas.
    _reserve(mobile_digest(f"{action}.address", remote_addr), 30)
    window = _reserve(mobile_digest(f"{action}.email", email), limit)
    _purge_expired(window)


def _purge_expired(account):
    if account.attempts == 1:
        expired = list(MobileLoginWindow.objects.filter(
            expires_at__lte=timezone.now()
        ).values_list("pk", flat=True)[:50])
        MobileLoginWindow.objects.filter(
            pk__in=expired, expires_at__lte=timezone.now()
        ).delete()


def clear_failures(account):
    MobileLoginWindow.objects.filter(
        pk=account.pk, expires_at=account.expires_at, attempts=account.attempts
    ).delete()

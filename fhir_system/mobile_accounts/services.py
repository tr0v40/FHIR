import re
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import Group
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.debug import sensitive_variables

from .models import MobileAccessSettings, MobileSession, MobileUserProfile, mobile_digest
from .throttling import clear_failures, reserve_login


ACCESS_GROUP = "TELIX_MOBILE_ACCESS"
SESSION_LIFETIME = timedelta(days=7)
TOKEN_PATTERN = re.compile(r"tm1_[0-9a-f]{64}")


class MobileAccessError(Exception):
    def __init__(self, code):
        self.code = code
        super().__init__(code)


def locked_profiles():
    # Mesmo bloqueio na emissão, na revalidação e na alteração do perfil.
    return MobileUserProfile.objects.select_related("user").select_for_update(of=("self",))


def revoke_profile_sessions(profile):
    return profile.sessions.filter(revoked_at__isnull=True).update(revoked_at=timezone.now())


def access_settings():
    config = MobileAccessSettings.objects.filter(pk=1).first()
    if not config or config.access_mode not in MobileAccessSettings.AccessMode.values:
        return None
    return config


def sync_mobile_group(profile):
    """Somente em transições controladas, com o perfil bloqueado para escrita."""
    if not profile.mobile_only:
        return
    if profile.identity_valid and profile.is_approved and profile.email_verified:
        group, _ = Group.objects.select_for_update().get_or_create(name=ACCESS_GROUP)
        if group.permissions.exists():
            raise MobileAccessError("access_unavailable")
        profile.user.groups.add(group)
    else:
        profile.user.groups.remove(*Group.objects.filter(name=ACCESS_GROUP))


def has_mobile_access(profile):
    groups = profile.user.groups.filter(name=ACCESS_GROUP)
    return (
        profile.identity_valid and profile.is_approved and profile.email_verified
        and groups.exists()
        and not (profile.mobile_only and groups.filter(permissions__isnull=False).exists())
    )


def _access_error(profile, *, logout=False):
    if not has_mobile_access(profile):
        revoke_profile_sessions(profile)
        return "access_denied"

    # O logout só revoga a própria sessão, inclusive durante manutenção.
    if logout:
        return None
    config = access_settings()
    # Os modos regulam cadastro. Nenhum deles dispensa as condições acima.
    if not config:
        return "access_unavailable"
    if config.maintenance_mode:
        return "maintenance"
    return None


def _touch(profile, now):
    MobileUserProfile.objects.filter(pk=profile.pk).update(last_mobile_access=now)


@sensitive_variables("password", "encoded", "token")
def login(*, username, password, remote_addr, device_id=None):
    window = reserve_login(username, remote_addr)
    identity = MobileUserProfile.objects.filter(
        mobile_email=username.casefold()
    ).values_list("user_id", "mobile_password_hash").first()
    legacy_active = False
    if identity:
        user_id, encoded = identity
    else:
        user = get_user_model().objects.filter(
            username=username, mobile_profile__mobile_email__isnull=True,
        ).only("pk", "password", "is_active").first()
        user_id, encoded = (user.pk, user.password) if user else (None, "")
        legacy_active = bool(user and user.is_active)
    # Não chamar o backend web nem atualizar a senha Django durante o login.
    if not check_password(password, encoded) or not user_id:
        raise MobileAccessError("invalid_credentials")
    clear_failures(window)

    with transaction.atomic():
        profile = locked_profiles().filter(user_id=user_id).first()
        if profile is None:
            if not legacy_active:
                raise MobileAccessError("invalid_credentials")
            raise MobileAccessError("access_denied")
        if not constant_time_compare(profile.credential, encoded) or (
            profile.mobile_only and profile.mobile_email != username.casefold()
        ):
            raise MobileAccessError("invalid_credentials")

        error = _access_error(profile)
        if not error:
            now = timezone.now()
            device_hash = mobile_digest("device", device_id or secrets.token_hex(32))
            profile.sessions.filter(
                device_hash=device_hash, revoked_at__isnull=True
            ).update(revoked_at=now)
            token = "tm1_" + secrets.token_hex(32)
            profile.sessions.create(
                token_hash=mobile_digest("token", token),
                credentials_hash=mobile_digest("credentials", encoded),
                device_hash=device_hash,
                expires_at=now + SESSION_LIFETIME,
            )
            _touch(profile, now)
            return profile.user, token

    # A negação não deve desfazer revogações feitas na transação.
    raise MobileAccessError(error if profile.identity_valid else "invalid_credentials")


@sensitive_variables("token")
def authenticate_session(token, *, logout=False):
    if not TOKEN_PATTERN.fullmatch(token):
        raise MobileAccessError("invalid_session")
    active = MobileSession.objects.filter(
        token_hash=mobile_digest("token", token), revoked_at__isnull=True
    )
    profile_id = active.values_list("profile_id", flat=True).first()
    if profile_id is None:
        raise MobileAccessError("invalid_session")

    with transaction.atomic():
        profile = locked_profiles().filter(pk=profile_id).first()
        # Reconsultar depois de obter o bloqueio: pode ter ocorrido rotação ou logout.
        session = active.select_for_update().filter(profile_id=profile_id).first()
        now = timezone.now()
        if profile is None or session is None or session.expires_at <= now:
            raise MobileAccessError("invalid_session")

        error = _access_error(profile, logout=logout)
        if not profile.identity_valid:
            error = "invalid_session"
        current = mobile_digest("credentials", profile.credential)
        if not constant_time_compare(session.credentials_hash, current):
            profile.sessions.filter(
                revoked_at__isnull=True, credentials_hash=session.credentials_hash
            ).update(revoked_at=now)
            error = "invalid_session"
        if not error:
            if not logout:
                _touch(profile, now)
            return profile.user, session

    raise MobileAccessError(error)


def revoke_session(session):
    MobileSession.objects.filter(pk=session.pk, revoked_at__isnull=True).update(
        revoked_at=timezone.now()
    )

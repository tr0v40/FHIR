"""Cadastro e recuperação restritos às identidades originadas no Telix Mobile."""

import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import is_password_usable, make_password
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from django.views.decorators.debug import sensitive_variables

from .delivery import deliver_on_commit
from .models import (
    MobileAccessSettings, MobileAdminEvent, MobileChallenge, MobileUserProfile, mobile_digest,
)
from .services import (
    MobileAccessError, access_settings, has_mobile_access, locked_profiles,
    revoke_profile_sessions, sync_mobile_group,
)
from .throttling import reserve_action


Mode = MobileAccessSettings.AccessMode
Status = MobileUserProfile.ApprovalStatus
Purpose = MobileChallenge.Purpose
TOKEN_MINUTES = {Purpose.VERIFY: 30, Purpose.RESET: 15}
SUBJECTS = {
    Purpose.VERIFY: "Confirme seu e-mail no Telix Mobile",
    Purpose.RESET: "Recuperação de senha do Telix Mobile",
}
MAX_FAILURES = 5


def require_access(*, registration=False):
    config = access_settings()
    if config is None:
        raise MobileAccessError("access_unavailable")
    if config.maintenance_mode:
        raise MobileAccessError("maintenance")
    if registration and (not config.registration_enabled or config.access_mode == Mode.RESTRICTED):
        raise MobileAccessError("registration_disabled")
    return config


def _digest(profile, purpose, token):
    return mobile_digest(
        f"challenge.{purpose}",
        f"{profile.pk}:{profile.mobile_email}:{profile.mobile_password_hash}:{token}",
    )


@sensitive_variables()
def _issue(profile, purpose):
    token = secrets.token_hex(32)
    minutes = TOKEN_MINUTES[purpose]
    profile.challenges.update_or_create(
        purpose=purpose,
        defaults={
            "token_hash": _digest(profile, purpose, token),
            "expires_at": timezone.now() + timedelta(minutes=minutes),
            "failures": 0,
        },
    )
    instructions = ""
    if purpose == Purpose.VERIFY and not is_password_usable(profile.mobile_password_hash):
        instructions = (
            'Abra "Confirmar e-mail" no Telix Mobile e informe o código acima. '
            'Após a aprovação administrativa, selecione "Esqueci minha senha" '
            'e use o novo código recebido para definir sua senha exclusiva do aplicativo.'
        )
    deliver_on_commit(profile.mobile_email, SUBJECTS[purpose], token, minutes, instructions)


def issue_verification(profile):
    _issue(profile, Purpose.VERIFY)


def duplicate_identity(email, phone):
    return (
        get_user_model().objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists()
        or MobileUserProfile.objects.filter(
            Q(mobile_email=email) | Q(phone=phone, mobile_email__isnull=False)
        ).exists()
    )


def new_mobile_identity(email, full_name):
    first, _, last = full_name.partition(" ")
    user = get_user_model()(
        username="tm_" + secrets.token_hex(24), email=email, first_name=first, last_name=last,
        is_active=False, is_staff=False, is_superuser=False,
    )
    user.set_unusable_password()
    return user


@sensitive_variables()
def register(*, email, full_name, phone, password, terms_version, privacy_version,
             terms_accepted, privacy_acknowledged, email_marketing_opt_in,
             whatsapp_marketing_opt_in, remote_addr):
    require_access(registration=True)
    reserve_action("register", email, remote_addr, limit=3)
    if terms_accepted is not True or privacy_acknowledged is not True:
        raise MobileAccessError("invalid_consent")
    user = new_mobile_identity(email, full_name)
    _validate_password(password, user)
    # Mesmo custo de hash nos pedidos duplicados. Jamais atualizar um cadastro existente.
    encoded = make_password(password)
    if duplicate_identity(email, phone):
        return
    try:
        with transaction.atomic():
            config = require_access(registration=True)
            now = timezone.now()
            user.save(force_insert=True)
            profile = MobileUserProfile.objects.create(
                user=user, phone=phone, mobile_email=email, mobile_password_hash=encoded,
                public_signup=config.access_mode == Mode.PUBLIC,
                terms_version=terms_version, terms_accepted_at=now,
                privacy_version=privacy_version, privacy_acknowledged_at=now,
                email_marketing_opt_in=email_marketing_opt_in,
                whatsapp_marketing_opt_in=whatsapp_marketing_opt_in,
                email_opt_in_updated_at=now, whatsapp_opt_in_updated_at=now,
            )
            issue_verification(profile)
    except IntegrityError:
        # Uma corrida nos índices únicos desfaz inclusive o User recém-criado.
        if not duplicate_identity(email, phone):
            raise


@sensitive_variables("password")
def _validate_password(password, user):
    try:
        validate_password(password, user=user)
    except ValidationError as exc:
        raise MobileAccessError("weak_password") from exc


def _eligible(email, purpose):
    # A confirmação e a troca de senha dependem também do endereço atual do User.
    profile = locked_profiles().select_for_update(of=("self", "user")).filter(
        mobile_email=email,
    ).first()
    if not profile or not profile.identity_valid:
        return None
    if purpose == Purpose.VERIFY:
        if profile.approval_status in (Status.PENDING, Status.APPROVED) and not profile.email_verified:
            return profile
    elif purpose == Purpose.RESET and has_mobile_access(profile):
        return profile
    return None


def request_token(*, purpose, email, remote_addr):
    require_access()
    reserve_action(f"issue.{purpose}", email, remote_addr, limit=3)
    with transaction.atomic():
        profile = _eligible(email, purpose)
        if profile:
            _issue(profile, purpose)


def _verify(profile, config):
    now = timezone.now()
    profile.email_verified_at = now
    fields = ["email_verified_at", "updated_at"]
    # Uma mudança de política não deve promover cadastros que exigiam revisão.
    if (
        profile.public_signup and config.access_mode == Mode.PUBLIC
        and config.registration_enabled and profile.approval_status == Status.PENDING
    ):
        profile.approval_status = Status.APPROVED
        profile.approved_at = now
        fields.extend(["approval_status", "approved_at"])
        MobileAdminEvent.objects.create(
            operation="approve", affected_user=profile.user,
            previous_state={"approval_status": Status.PENDING},
            new_state={"approval_status": Status.APPROVED},
            reason="Aprovação automática após confirmação de cadastro público.",
        )
    profile.save(update_fields=fields)
    sync_mobile_group(profile)


@sensitive_variables("token", "new_password")
def redeem(*, purpose, email, token, remote_addr, new_password=None):
    require_access()
    reserve_action(f"redeem.{purpose}", email, remote_addr, limit=10)
    with transaction.atomic():
        profile = _eligible(email, purpose)
        challenge = profile.challenges.filter(purpose=purpose).first() if profile else None
        if challenge and challenge.expires_at <= timezone.now():
            challenge.delete()
        elif challenge and constant_time_compare(challenge.token_hash, _digest(profile, purpose, token)):
            config = require_access()
            if purpose == Purpose.VERIFY:
                _verify(profile, config)
            else:
                _validate_password(new_password, profile.user)
                profile.mobile_password_hash = make_password(new_password)
                profile.save(update_fields=["mobile_password_hash", "updated_at"])
                revoke_profile_sessions(profile)
            profile.challenges.all().delete()
            return
        elif challenge:
            challenge.failures += 1
            if challenge.failures >= MAX_FAILURES:
                challenge.delete()
            else:
                challenge.save(update_fields=["failures"])
    # Persistir tentativas e invalidações antes de responder com erro.
    raise MobileAccessError("invalid_challenge")

"""Operações exclusivas da administração mobile."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from .models import MobileAccessSettings, MobileAdminEvent, MobileUserProfile, ProfileOperation
from .services import MobileAccessError, locked_profiles, revoke_profile_sessions, sync_mobile_group


Status = MobileUserProfile.ApprovalStatus
CONFIG_FIELDS = ("access_mode", "registration_enabled", "biometric_enabled", "maintenance_mode")
EXPORTS = (ProfileOperation.EXPORT, ProfileOperation.EMAIL, ProfileOperation.WHATSAPP)


def with_active_sessions(queryset):
    return queryset.annotate(
        active_sessions=Count(
            "sessions",
            filter=Q(sessions__revoked_at__isnull=True, sessions__expires_at__gt=timezone.now()),
            distinct=True,
        )
    )


def can_operate(actor, operation):
    return (
        actor.is_active and actor.is_staff
        and actor.has_perm("mobile_accounts.view_mobileuserprofile")
        and actor.has_perm(f"mobile_accounts.{operation.permission}")
    )


def checked_reason(reason):
    reason = (reason or "").strip()
    if not reason or len(reason) > 300:
        raise ValidationError("Informe um motivo de até 300 caracteres para a operação.")
    return reason


def _settings_state(config):
    return {name: getattr(config, name) for name in CONFIG_FIELDS}


@transaction.atomic
def initialize_settings():
    config, created = MobileAccessSettings.objects.get_or_create(
        pk=1,
        defaults={
            "access_mode": MobileAccessSettings.AccessMode.RESTRICTED,
            "registration_enabled": False,
            "biometric_enabled": False,
            "maintenance_mode": False,
        },
    )
    if created:
        MobileAdminEvent.objects.create(
            operation=MobileAdminEvent.INITIALIZE,
            previous_state={}, new_state=_settings_state(config),
            reason="Inicialização pelo comando init_mobile_settings.",
        )
    return created


def locked_settings(version):
    config = MobileAccessSettings.objects.select_for_update().filter(pk=1).first()
    if not config or config.updated_at.isoformat() != version:
        raise ValidationError("A configuração mudou. Recarregue a página antes de salvar.")
    return config


@transaction.atomic
def save_settings(actor, config, version, reason):
    if not (
        actor.is_active and actor.is_staff
        and actor.has_perm("mobile_accounts.change_mobileaccesssettings")
    ):
        raise PermissionDenied
    reason = checked_reason(reason)
    previous = locked_settings(version)
    if config.pk != previous.pk:
        raise ValidationError("Configuração inválida.")
    config.full_clean()
    config.updated_by = actor
    config.save(update_fields=[*CONFIG_FIELDS, "updated_by", "updated_at"])
    MobileAdminEvent.objects.create(
        actor=actor, operation=MobileAdminEvent.CONFIGURE, reason=reason,
        previous_state=_settings_state(previous), new_state=_settings_state(config),
    )


def _transition(profile, operation, actor):
    status = profile.approval_status
    if operation == ProfileOperation.APPROVE and status in (Status.PENDING, Status.REJECTED):
        profile.approval_status = Status.APPROVED
        profile.approved_at = timezone.now()
        profile.approved_by = actor
    elif operation == ProfileOperation.REJECT and status == Status.PENDING:
        profile.approval_status = Status.REJECTED
        profile.approved_at = None
        profile.approved_by = None
    elif operation == ProfileOperation.BLOCK and status in (
        Status.PENDING, Status.APPROVED, Status.REJECTED
    ):
        profile.status_before_block = status
        profile.approval_status = Status.BLOCKED
    elif operation == ProfileOperation.REACTIVATE and status == Status.BLOCKED:
        # Bloqueios legados, sem origem comprovada, voltam para avaliação.
        origin = profile.status_before_block
        profile.approval_status = (
            origin if origin in (Status.APPROVED, Status.REJECTED) else Status.PENDING
        )
        profile.status_before_block = ""
    elif operation != ProfileOperation.REVOKE:
        raise ValidationError("Há perfis incompatíveis com a ação. Nenhuma alteração foi salva.")


@transaction.atomic
def apply_profile_action(actor, queryset, operation, reason):
    if operation in EXPORTS or not can_operate(actor, operation):
        raise PermissionDenied
    reason = checked_reason(reason)
    # A consulta do Admin pode ter agregações. Bloquear os perfis sem GROUP BY,
    # sempre na mesma ordem, antes de tocar nas sessões (como no login).
    versions = dict(queryset.values_list("pk", "updated_at"))
    profiles = list(locked_profiles().filter(pk__in=versions.keys()).order_by("pk"))
    if (
        not versions or len(profiles) != len(versions)
        or any(profile.updated_at != versions[profile.pk] for profile in profiles)
    ):
        raise ValidationError("A seleção mudou. Atualize a lista e selecione novamente.")
    for profile in profiles:
        before = profile.approval_status
        _transition(profile, operation, actor)
        revoked = revoke_profile_sessions(profile)
        if operation != ProfileOperation.REVOKE:
            profile.save(update_fields=[
                "approval_status", "status_before_block", "approved_at", "approved_by", "updated_at",
            ])
            if profile.mobile_only:
                if not profile.is_approved:
                    profile.challenges.all().delete()
                try:
                    sync_mobile_group(profile)
                except MobileAccessError as exc:
                    raise ValidationError("Revise as permissões do grupo mobile.") from exc
        MobileAdminEvent.objects.create(
            operation=operation, actor=actor, affected_user=profile.user, reason=reason,
            previous_state={"approval_status": before, "unrevoked_sessions": revoked},
            new_state={"approval_status": profile.approval_status, "unrevoked_sessions": 0},
        )
    return len(profiles)

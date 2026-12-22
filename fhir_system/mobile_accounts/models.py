from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models, transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac


def mobile_digest(purpose, value):
    return salted_hmac(f"telix.mobile.{purpose}", value, algorithm="sha256").hexdigest()


class ProfileOperation(models.TextChoices):
    APPROVE = "approve", "Aprovar acesso mobile"
    REJECT = "reject", "Rejeitar solicitação mobile"
    BLOCK = "block", "Bloquear acesso mobile"
    REACTIVATE = "reactivate", "Reativar perfil mobile"
    REVOKE = "revoke_sessions", "Revogar sessões mobile"
    EXPORT = "export_operational", "Exportar CSV operacional"
    EMAIL = "export_email", "Exportar CSV de e-mails autorizados"
    WHATSAPP = "export_whatsapp", "Exportar CSV de WhatsApp autorizados"

    @property
    def permission(self):
        return f"{self.value}_mobileuserprofile"


class MobileAccessSettings(models.Model):

    class AccessMode(models.TextChoices):
        RESTRICTED = "RESTRICTED", "Acesso restrito"
        APPROVAL_REQUIRED = "APPROVAL_REQUIRED", "Cadastro com aprovação"
        PUBLIC = "PUBLIC", "Cadastro público"

    id = models.PositiveSmallIntegerField(
        primary_key=True,
        default=1,
        editable=False,
    )

    access_mode = models.CharField(
        "Política de acesso",
        max_length=30,
        choices=AccessMode.choices,
        default=AccessMode.APPROVAL_REQUIRED,
    )

    registration_enabled = models.BooleanField(
        "Permitir novos cadastros",
        default=True,
    )

    biometric_enabled = models.BooleanField(
        "Permitir autenticação biométrica",
        default=True,
    )

    maintenance_mode = models.BooleanField(
        "Modo manutenção",
        default=False,
    )

    updated_at = models.DateTimeField(
        "Última atualização",
        auto_now=True,
    )

    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Alterado por", editable=False,
        on_delete=models.SET_NULL, null=True, related_name="+",
    )

    class Meta:
        verbose_name = "Configuração do aplicativo"
        verbose_name_plural = "Configurações do aplicativo"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(id=1),
                name="mobile_access_settings_singleton",
            ),
        ]

    def __str__(self):
        return "Configurações Telix Mobile"


class MobileUserProfile(models.Model):

    class ApprovalStatus(models.TextChoices):
        PENDING = "PENDING", "Aguardando aprovação"
        APPROVED = "APPROVED", "Aprovado"
        REJECTED = "REJECTED", "Recusado"
        BLOCKED = "BLOCKED", "Bloqueado"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mobile_profile",
        verbose_name="Usuário",
    )

    phone = models.CharField(
        "Celular / WhatsApp",
        max_length=16,
        validators=[
            RegexValidator(
                regex=r"^\+[1-9]\d{7,14}$",
                message="Informe um telefone no formato internacional.",
            ),
        ],
        db_index=True,
    )

    email_verified_at = models.DateTimeField(
        "Confirmação de e-mail",
        null=True,
        blank=True,
    )

    verified_email_hash = models.CharField(max_length=64, blank=True, editable=False)

    # Nulo nos perfis legados. Nunca inferir a origem pelo e-mail de auth.User.
    mobile_email = models.EmailField(null=True, unique=True, editable=False)
    mobile_password_hash = models.CharField(max_length=128, blank=True, editable=False)
    public_signup = models.BooleanField(default=False, editable=False)

    status_before_block = models.CharField(
        max_length=20, blank=True, editable=False, choices=ApprovalStatus.choices,
    )

    approval_status = models.CharField(
        "Status da aprovação",
        max_length=20,
        choices=ApprovalStatus.choices,
        default=ApprovalStatus.PENDING,
        db_index=True,
    )

    approved_at = models.DateTimeField(
        "Data de aprovação",
        null=True,
        blank=True,
    )

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="mobile_users_approved",
        verbose_name="Aprovado por",
    )

    terms_version = models.CharField(
        "Versão dos termos de uso",
        max_length=30,
        blank=True,
    )

    terms_accepted_at = models.DateTimeField(
        "Aceite dos termos de uso",
        null=True,
        blank=True,
    )

    privacy_version = models.CharField(
        "Versão da política de privacidade",
        max_length=30,
        blank=True,
    )

    privacy_acknowledged_at = models.DateTimeField(
        "Ciência da política de privacidade",
        null=True,
        blank=True,
    )

    email_marketing_opt_in = models.BooleanField(
        "Autoriza comunicação por e-mail",
        default=False,
    )

    whatsapp_marketing_opt_in = models.BooleanField(
        "Autoriza comunicação por WhatsApp",
        default=False,
    )

    email_opt_in_updated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    whatsapp_opt_in_updated_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    last_mobile_access = models.DateTimeField(
        "Último acesso ao aplicativo",
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        "Data de cadastro",
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        "Última atualização",
        auto_now=True,
    )

    class Meta:
        verbose_name = "Usuário Telix Mobile"
        verbose_name_plural = "Usuários Telix Mobile"
        ordering = ["-created_at"]
        permissions = [(op.permission, op.label) for op in ProfileOperation]
        constraints = [
            models.UniqueConstraint(
                fields=["phone"], condition=models.Q(mobile_email__isnull=False),
                name="mobile_signup_phone_unique",
            ),
        ]

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    @property
    def mobile_only(self):
        return self.mobile_email is not None

    @property
    def identity_valid(self):
        if not self.mobile_only:
            return self.user.is_active and self.user.has_usable_password()
        return (
            not self.user.is_active and not self.user.is_staff and not self.user.is_superuser
            and not self.user.has_usable_password() and bool(self.mobile_password_hash)
            and self.user.email == self.mobile_email
        )

    @property
    def credential(self):
        return self.mobile_password_hash if self.mobile_only else self.user.password

    def _email_digest(self):
        return mobile_digest("email", f"{self.user_id}:{self.user.email}")

    @property
    def email_verified(self):
        return bool(
            self.email_verified_at
            and self.email_verified_at <= timezone.now()
            and self.user.email.strip()
            and constant_time_compare(self.verified_email_hash, self._email_digest())
        )

    @property
    def is_approved(self):
        return self.approval_status == self.ApprovalStatus.APPROVED

    @transaction.atomic
    def save(self, *args, **kwargs):
        fields = kwargs.get("update_fields")
        previous = None
        if not self._state.adding:
            previous = type(self).objects.select_for_update().only(
                "email_verified_at", "user"
            ).get(pk=self.pk)

        # Só uma nova confirmação explícita vincula a data ao endereço confirmado.
        if fields is None or "email_verified_at" in fields:
            if previous is None or previous.email_verified_at != self.email_verified_at:
                self.verified_email_hash = ""
                if (
                    self.email_verified_at
                    and self.email_verified_at <= timezone.now()
                    and self.user.email.strip()
                ):
                    self.verified_email_hash = self._email_digest()
                if fields is not None:
                    kwargs["update_fields"] = set(fields) | {"verified_email_hash"}

        super().save(*args, **kwargs)
        if previous and (
            not self.is_approved
            or not self.email_verified
            or previous.email_verified_at != self.email_verified_at
            or previous.user_id != self.user_id
        ):
            self.sessions.filter(revoked_at__isnull=True).update(revoked_at=timezone.now())


class MobileChallenge(models.Model):
    class Purpose(models.TextChoices):
        VERIFY = "verify", "Confirmação de e-mail"
        RESET = "reset", "Recuperação de senha"

    profile = models.ForeignKey(
        MobileUserProfile, on_delete=models.CASCADE, related_name="challenges"
    )
    purpose = models.CharField(max_length=10, choices=Purpose.choices)
    token_hash = models.CharField(max_length=64, editable=False)
    expires_at = models.DateTimeField(db_index=True)
    failures = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "purpose"], name="mobile_challenge_per_purpose"
            ),
        ]


class MobileSession(models.Model):
    profile = models.ForeignKey(
        MobileUserProfile, on_delete=models.CASCADE, related_name="sessions"
    )
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    device_hash = models.CharField(max_length=64, editable=False)
    credentials_hash = models.CharField(max_length=64, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "device_hash"],
                condition=models.Q(revoked_at__isnull=True),
                name="mobile_session_per_device",
            ),
        ]


class MobileLoginWindow(models.Model):
    key_hash = models.CharField(max_length=64, primary_key=True, editable=False)
    attempts = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)


class MobileAdminEvent(models.Model):
    INITIALIZE = "initialize"
    PROVISION = "provision"
    CONFIGURE = "configure"
    OPERATIONS = ProfileOperation.choices + [
        (INITIALIZE, "Inicializar configuração"),
        (CONFIGURE, "Alterar configuração"),
        (PROVISION, "Criar usuário exclusivo Mobile"),
    ]
    operation = models.CharField("Operação", max_length=32, choices=OPERATIONS)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Responsável", on_delete=models.SET_NULL,
        related_name="+", null=True,
    )
    affected_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="Usuário afetado", on_delete=models.SET_NULL,
        related_name="+", null=True,
    )
    previous_state = models.JSONField("Estado anterior")
    new_state = models.JSONField("Novo estado")
    reason = models.CharField("Motivo", max_length=300)
    created_at = models.DateTimeField("Data e horário", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Evento administrativo mobile"
        verbose_name_plural = "Histórico administrativo mobile"
        ordering = ["-created_at", "-pk"]
        default_permissions = ("view",)

    def __str__(self):
        return self.get_operation_display()

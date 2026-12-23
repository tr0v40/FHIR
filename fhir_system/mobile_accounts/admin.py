from functools import partial

from django import forms
from django.contrib import admin, messages
from django.contrib.admin.helpers import ActionForm
from django.contrib.admin.options import IS_POPUP_VAR
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import reverse

from .administration import (
    CONFIG_FIELDS, EXPORTS, apply_profile_action, can_operate, can_provision, locked_settings,
    provision_mobile_user, save_settings, with_active_sessions,
)
from .exports import export_profiles
from .models import MobileAccessSettings, MobileAdminEvent, MobileUserProfile, ProfileOperation


class MobileSettingsForm(forms.ModelForm):
    reason = forms.CharField(
        label="Motivo", max_length=300,
        help_text="Não inclua dados pessoais, clínicos ou credenciais.",
    )
    version = forms.CharField(widget=forms.HiddenInput)

    class Meta:
        model = MobileAccessSettings
        fields = CONFIG_FIELDS

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.updated_at:
            self.initial["version"] = self.instance.updated_at.isoformat()

    def clean(self):
        data = super().clean()
        if "version" in data:
            # A transação do changeform_view mantém o bloqueio até save_model.
            locked_settings(data["version"])
        return data


class MobileActionForm(ActionForm):
    reason = forms.CharField(
        label="Motivo", max_length=300, required=False,
        widget=forms.TextInput(attrs={
            "placeholder": "Motivo obrigatório (sem dados pessoais)",
            "aria-label": "Motivo da ação",
            "size": 40,
        }),
    )


@admin.register(MobileAccessSettings)
class MobileAccessSettingsAdmin(admin.ModelAdmin):
    form = MobileSettingsForm
    actions = None

    list_display = (
        "access_mode",
        "registration_enabled",
        "biometric_enabled",
        "maintenance_mode",
        "updated_by",
        "updated_at",
    )

    readonly_fields = (
        "updated_by",
        "updated_at",
    )

    fieldsets = (
        (
            "Política de acesso",
            {
                "fields": (
                    "access_mode",
                    "registration_enabled",
                )
            },
        ),
        (
            "Configurações do aplicativo",
            {
                "fields": (
                    "biometric_enabled",
                    "maintenance_mode",
                )
            },
        ),
        (
            "Auditoria",
            {
                "fields": (
                    "updated_by",
                    "updated_at",
                )
            },
        ),
    )

    def get_fieldsets(self, request, obj=None):
        sections = super().get_fieldsets(request, obj)
        if self.has_change_permission(request, obj):
            return sections + (("Alteração", {"fields": ("reason", "version")}),)
        return sections

    def save_model(self, request, obj, form, change):
        save_settings(request.user, obj, form.cleaned_data["version"], form.cleaned_data["reason"])

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class MobileInvitationForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    full_name = forms.CharField(label="Nome completo", max_length=150)
    email = forms.EmailField(label="E-mail", max_length=254)
    phone = forms.RegexField(
        label="Celular / WhatsApp", regex=r"^\+[1-9][0-9]{7,14}$", max_length=16,
        help_text="Use o formato internacional, com +, código do país e DDD, sem espaços.",
    )
    reason = forms.CharField(
        label="Motivo", max_length=300,
        help_text="Não inclua dados pessoais, clínicos ou credenciais.",
    )


@admin.register(MobileUserProfile)
class MobileUserProfileAdmin(admin.ModelAdmin):
    action_form = MobileActionForm

    list_display = (
        "full_name",
        "identity_origin",
        "user_email",
        "phone",
        "approval_status",
        "email_confirmed",
        "email_marketing_opt_in",
        "whatsapp_marketing_opt_in",
        "created_at",
        "last_mobile_access",
        "session_count",
    )

    list_filter = (
        "approval_status",
        "email_verified_at",
        "email_marketing_opt_in",
        "whatsapp_marketing_opt_in",
        "created_at",
        "last_mobile_access",
    )

    search_fields = (
        "user__username",
        "user__first_name",
        "user__last_name",
        "user__email",
        "phone",
    )

    list_select_related = (
        "user",
        "approved_by",
    )

    ordering = ("-created_at",)

    list_per_page = 50

    date_hierarchy = "created_at"

    readonly_fields = (
        "user",
        "identity_origin",
        "full_name",
        "user_email",
        "phone",
        "email_confirmed",
        "email_verified_at",
        "approval_status",
        "approved_at",
        "approved_by",
        "terms_version",
        "terms_accepted_at",
        "privacy_version",
        "privacy_acknowledged_at",
        "email_marketing_opt_in",
        "whatsapp_marketing_opt_in",
        "email_opt_in_updated_at",
        "whatsapp_opt_in_updated_at",
        "last_mobile_access",
        "session_count",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        (
            "Dados cadastrais",
            {
                "fields": (
                    "user",
                    "identity_origin",
                    "full_name",
                    "user_email",
                    "phone",
                )
            },
        ),
        (
            "Acesso e aprovação",
            {
                "fields": (
                    "approval_status",
                    "email_confirmed",
                    "email_verified_at",
                    "approved_at",
                    "approved_by",
                )
            },
        ),
        (
            "Comunicações e consentimentos",
            {
                "fields": (
                    "email_marketing_opt_in",
                    "email_opt_in_updated_at",
                    "whatsapp_marketing_opt_in",
                    "whatsapp_opt_in_updated_at",
                )
            },
        ),
        (
            "Termos e privacidade",
            {
                "fields": (
                    "terms_version",
                    "terms_accepted_at",
                    "privacy_version",
                    "privacy_acknowledged_at",
                ),
                "classes": ("collapse",),
            },
        ),
        (
            "Histórico de acesso",
            {
                "fields": (
                    "last_mobile_access",
                    "session_count",
                    "created_at",
                    "updated_at",
                ),
            },
        ),
    )

    def get_queryset(self, request):
        return with_active_sessions(super().get_queryset(request))

    def lookup_allowed(self, lookup, value, request=None):
        if lookup.split("__", 1)[0] in {
            "mobile_password_hash", "verified_email_hash", "challenges", "sessions",
        }:
            return False
        return super().lookup_allowed(lookup, value, request)

    def has_view_permission(self, request, obj=None):
        return request.user.has_perm("mobile_accounts.view_mobileuserprofile")

    def get_actions(self, request):
        if IS_POPUP_VAR in request.GET:
            return {}
        return {
            op.value: (partial(type(self).run_operation, operation=op), op.value, op.label)
            for op in ProfileOperation if can_operate(request.user, op)
        }

    def run_operation(self, request, queryset, *, operation):
        reason = request.POST.get("reason", "")
        try:
            if operation in EXPORTS:
                return export_profiles(request.user, queryset, operation, reason)
            count = apply_profile_action(request.user, queryset, operation, reason)
        except ValidationError as exc:
            self.message_user(request, " ".join(exc.messages), level=messages.ERROR)
        else:
            self.message_user(request, f"Operação realizada em {count} perfil(is).", messages.SUCCESS)

    @admin.display(description="Sessões ativas", ordering="active_sessions")
    def session_count(self, obj):
        return obj.active_sessions

    @admin.display(description="Origem da conta")
    def identity_origin(self, obj):
        return "Exclusiva do aplicativo" if obj.mobile_only else "Conta preexistente"

    @admin.display(
        description="Nome completo",
        ordering="user__first_name",
    )
    def full_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

    @admin.display(
        description="E-mail",
        ordering="user__email",
    )
    def user_email(self, obj):
        return obj.user.email or "-"

    @admin.display(
        description="E-mail confirmado",
        boolean=True,
        ordering="email_verified_at",
    )
    def email_confirmed(self, obj):
        return obj.email_verified

    def has_add_permission(self, request):
        return can_provision(request.user)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        if "_saveasnew" in request.POST:
            raise PermissionDenied
        if object_id is not None:
            return super().changeform_view(request, object_id, form_url, extra_context)
        if not self.has_add_permission(request) or IS_POPUP_VAR in request.GET:
            raise PermissionDenied
        form = MobileInvitationForm(request.POST if request.method == "POST" else None)
        list_url = reverse("admin:mobile_accounts_mobileuserprofile_changelist", current_app=self.admin_site.name)
        if form.is_valid():
            try:
                with transaction.atomic():
                    profile = provision_mobile_user(request.user, **form.cleaned_data)
                    self.log_addition(request, profile, "Criação de conta exclusiva Mobile.")
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                self.message_user(
                    request, "Conta criada e convite agendado. A aprovação administrativa continua pendente.",
                    messages.SUCCESS,
                )
                return redirect(list_url)
        request.current_app = self.admin_site.name
        return TemplateResponse(request, "admin/mobile_accounts/invite.html", {
            **self.admin_site.each_context(request),
            "opts": self.opts, "title": "Adicionar usuário", "form": form, "list_url": list_url,
        })

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(MobileAdminEvent)
class MobileAdminEventAdmin(admin.ModelAdmin):
    actions = None
    list_display = ("created_at", "operation", "actor", "affected_user", "reason")
    list_select_related = ("actor", "affected_user")
    list_filter = ("operation", "created_at")
    search_fields = ("actor__username", "affected_user__username")
    date_hierarchy = "created_at"
    list_per_page = 50
    readonly_fields = (
        "created_at", "operation", "actor", "affected_user", "previous_state", "new_state", "reason",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

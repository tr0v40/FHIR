import csv
import re
import unicodedata

from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone

from .administration import EXPORTS, can_operate, checked_reason, with_active_sessions
from .models import MobileAdminEvent, MobileUserProfile, ProfileOperation


HEADERS = {
    ProfileOperation.EXPORT: (
        "Nome", "E-mail", "Celular / WhatsApp", "Aprovação", "E-mail confirmado",
        "Cadastro", "Último acesso", "Sessões ativas", "Consentimento e-mail",
        "Consentimento WhatsApp",
    ),
    ProfileOperation.EMAIL: ("E-mail",),
    ProfileOperation.WHATSAPP: ("WhatsApp",),
}


def safe_cell(value):
    text = "" if value is None else str(value)
    text = "".join(
        " " if unicodedata.category(char) in ("Cc", "Cf") else char
        for char in text
    ).strip()
    if unicodedata.normalize("NFKC", text).lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def _local_time(value):
    return timezone.localtime(value).isoformat(timespec="seconds") if value else ""


def _rows(queryset, operation):
    queryset = queryset.select_related("user").order_by("pk")
    if operation == ProfileOperation.EXPORT:
        for profile in with_active_sessions(queryset).iterator(chunk_size=500):
            yield (
                profile.user.get_full_name(), profile.user.email, profile.phone,
                profile.get_approval_status_display(), profile.email_verified,
                _local_time(profile.created_at), _local_time(profile.last_mobile_access),
                profile.active_sessions, profile.email_marketing_opt_in,
                profile.whatsapp_marketing_opt_in,
            )
        return

    contacts = queryset.filter(approval_status=MobileUserProfile.ApprovalStatus.APPROVED)
    email = operation == ProfileOperation.EMAIL
    if email:
        contacts = contacts.filter(email_marketing_opt_in=True)
    else:
        contacts = contacts.filter(whatsapp_marketing_opt_in=True)
    seen = set()
    for profile in contacts.iterator(chunk_size=500):
        if profile.mobile_only:
            if not profile.identity_valid or not profile.email_verified:
                continue
        elif not profile.user.is_active:
            continue
        if email:
            if not profile.email_verified:
                continue
            value = profile.user.email
            try:
                validate_email(value)
            except ValidationError:
                continue
        else:
            value = profile.phone
            if not re.fullmatch(r"\+[1-9][0-9]{7,14}", value):
                continue
        if value.casefold() not in seen:
            seen.add(value.casefold())
            yield (value,)


@transaction.atomic
def export_profiles(actor, queryset, operation, reason):
    if operation not in EXPORTS or not can_operate(actor, operation):
        raise PermissionDenied
    reason = checked_reason(reason)
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="telix-{operation.value}.csv"'
    response["Cache-Control"] = "private, no-store"
    response["X-Content-Type-Options"] = "nosniff"
    response.write("\ufeff")
    writer = csv.writer(response, delimiter=";", quoting=csv.QUOTE_ALL)
    writer.writerow(HEADERS[operation])
    count = 0
    for row in _rows(queryset, operation):
        writer.writerow([safe_cell(value) for value in row])
        count += 1
    MobileAdminEvent.objects.create(
        actor=actor, operation=operation, reason=reason,
        previous_state={}, new_state={"exported_rows": count},
    )
    return response

"""Entrega após commit, sem persistir tokens brutos ou expor o destinatário em logs."""

import logging
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.views.decorators.debug import sensitive_variables


logger = logging.getLogger(__name__)
_workers = ThreadPoolExecutor(max_workers=2, thread_name_prefix="telix-mobile-mail")
_slots = BoundedSemaphore(64)


@sensitive_variables()
def _send(email, subject, token, minutes, instructions=""):
    try:
        body = (
            f"{subject}\n\n{token}\n\n"
            f"Use este token no Telix Mobile em até {minutes} minutos. "
            "Não o compartilhe. Se não fez a solicitação, ignore esta mensagem."
        )
        if instructions:
            body += "\n\n" + instructions
        if not send_mail(subject, body, None, [email]):
            logger.error("A entrega de e-mail mobile não foi aceita.")
    except Exception:
        logger.error("Falha na entrega de e-mail mobile.")


@sensitive_variables()
def deliver_on_commit(email, subject, token, minutes, instructions=""):
    def deliver():
        # O backend em memória permite inspeção determinística na suíte.
        if settings.EMAIL_BACKEND == "django.core.mail.backends.locmem.EmailBackend":
            _send(email, subject, token, minutes, instructions)
        elif _slots.acquire(blocking=False):
            try:
                job = _workers.submit(_send, email, subject, token, minutes, instructions)
            except RuntimeError:
                _slots.release()
                logger.error("Entrega de e-mail mobile indisponível.")
            else:
                job.add_done_callback(lambda _: _slots.release())
        else:
            logger.error("Limite de entregas de e-mail mobile atingido.")

    transaction.on_commit(deliver)

"""Celery tasks for sending emails
"""

import os
import logging
import pytz
import datetime as dt

from celery import shared_task

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.timezone import now

from campaignerapi.celery import app

from campaignerapi.util.other import (
    mask_email,
    snake_case_to_title_human,
)


LOGGER = logging.getLogger(__name__)



def send_email(subject, email_address, email_html_content):
    """Send email contents to a given email address

    :param subject: email subject
    :param email_address: single email address
    :param email_html_content: HTML content
    :return:
    """

    mail = EmailMultiAlternatives(
        subject=subject,
        from_email=os.getenv("DEFAULT_FROM_EMAIL"),
        to=[email_address],
    )

    mail.attach_alternative(email_html_content, "text/html")
    mail.send()

    LOGGER.info(
        "Email Sent",
        extra={
            "ids": {
                "email": mask_email(email_address),
            }
        },
    )


def render_email_template(template_path, body):
    context = {"body": body}
    return render_to_string(template_path, context)


@app.task
def send_email_task():
    """Send every active message that is due, including any missed earlier"""
    from campaignerapi.models import Messages

    due_ids = list(
        Messages.objects.filter(is_active=True, next_send_at__lte=now())
        .exclude(recipient="")
        .values_list("id", flat=True)
    )
    for message_id in due_ids:
        _send_if_due(message_id)


def _send_if_due(message_id):
    from campaignerapi.models import (
        Messages,
        SendLog,
    )

    with transaction.atomic():
        # Row lock stops overlapping task runs from sending the same email twice
        message = (
            Messages.objects.select_for_update(skip_locked=True)
            .filter(id=message_id, is_active=True, next_send_at__lte=now())
            .first()
        )
        if message is None:
            return

        error = ""
        try:
            email_html_content = render_email_template("email.html", message.body)
            send_email(message.subject, message.recipient, email_html_content)
        except Exception as exc:
            LOGGER.exception("Email failed for message %s", message.id)
            error = str(exc)
            message.next_send_at = now() + dt.timedelta(
                seconds=settings.SEND_RETRY_DELAY_SECONDS
            )
        else:
            message.send_count += 1
            if message.send_count >= message.max_sends:
                message.is_active = False
                message.next_send_at = None
            else:
                message.next_send_at = message.random_follow_up_datetime()

        message.save(
            update_fields=["send_count", "is_active", "next_send_at", "updated_at"]
        )
        SendLog.objects.create(
            message=message,
            recipient=message.recipient,
            subject=message.subject or "",
            succeeded=not error,
            error=error,
        )

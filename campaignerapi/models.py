import datetime as dt
import random

from django.conf import settings
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import JSONField
from django.utils import timezone

from campaignerapi.validators import date_is_present_or_future


class Messages(models.Model):
    class Meta:
        ordering = ("id",)

    subject = models.CharField(max_length=300, blank=True, null=True)
    body = JSONField(default=dict)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        editable=False,
        related_name="messages",
    )
    sending_datetime = models.DateTimeField(
        null=True, validators=[date_is_present_or_future]
    )
    recipient = models.EmailField(default="")
    is_active = models.BooleanField(
        default=True, help_text="Untick to stop sending, e.g. once resolved."
    )
    max_sends = models.PositiveIntegerField(
        default=5,
        validators=[MinValueValidator(1)],
        help_text="Total emails to send, including the first one.",
    )
    send_count = models.PositiveIntegerField(default=0, editable=False)
    next_send_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, editable=False)
    updated_at = models.DateTimeField(auto_now=True, editable=False, null=True)

    def save(self, *args, **kwargs):
        # Partial saves (used by the send task) manage the schedule themselves
        if kwargs.get("update_fields") is None:
            if self.send_count == 0:
                self.next_send_at = self.sending_datetime
            elif self.send_count >= self.max_sends:
                self.is_active = False
                self.next_send_at = None
            elif self.is_active and self.next_send_at is None:
                self.next_send_at = self.random_follow_up_datetime()
        super().save(*args, **kwargs)

    @staticmethod
    def random_follow_up_datetime():
        delay = random.randint(
            settings.FOLLOW_UP_MIN_DELAY_SECONDS,
            settings.FOLLOW_UP_MAX_DELAY_SECONDS,
        )
        return timezone.now() + dt.timedelta(seconds=delay)


class SendLog(models.Model):
    class Meta:
        ordering = ("-attempted_at",)

    message = models.ForeignKey(
        Messages, on_delete=models.CASCADE, related_name="send_logs"
    )
    recipient = models.EmailField()
    subject = models.CharField(max_length=300, blank=True)
    succeeded = models.BooleanField()
    error = models.TextField(blank=True)
    attempted_at = models.DateTimeField(auto_now_add=True)

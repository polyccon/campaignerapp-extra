import datetime as dt
from unittest import mock

from django.core import mail
from django.test import (
    TestCase,
    override_settings,
)
from django.utils import timezone

from campaignerapi.models import Messages
from campaignerapi.tasks import send_email_task


@override_settings(
    FOLLOW_UP_MIN_DELAY_SECONDS=60,
    FOLLOW_UP_MAX_DELAY_SECONDS=120,
)
class SendEmailTaskTests(TestCase):
    def create(self, **kwargs):
        kwargs.setdefault("recipient", "airline@example.com")
        kwargs.setdefault("sending_datetime", timezone.now() - dt.timedelta(days=2))
        return Messages.objects.create(subject="Lost bag", **kwargs)

    def make_due(self, message):
        Messages.objects.filter(id=message.id).update(next_send_at=timezone.now())

    def test_saving_does_not_send(self):
        self.create()
        self.assertEqual(len(mail.outbox), 0)

    def test_sends_once_and_schedules_random_follow_up(self):
        message = self.create()
        before = timezone.now()

        send_email_task()
        send_email_task()

        message.refresh_from_db()
        self.assertEqual([m.to for m in mail.outbox], [["airline@example.com"]])
        self.assertEqual(message.send_count, 1)
        self.assertGreaterEqual(message.next_send_at, before + dt.timedelta(seconds=60))
        self.assertLessEqual(
            message.next_send_at, timezone.now() + dt.timedelta(seconds=120)
        )
        self.assertTrue(message.send_logs.get().succeeded)

    def test_stops_at_max_sends_and_can_be_extended(self):
        message = self.create(max_sends=2)
        for _ in range(3):
            send_email_task()
            self.make_due(message)
        message.refresh_from_db()
        self.assertEqual(len(mail.outbox), 2)
        self.assertFalse(message.is_active)

        message.next_send_at = None
        message.max_sends = 3
        message.is_active = True
        message.save()
        self.assertIsNotNone(message.next_send_at)

    def test_skips_inactive_future_and_missing_recipient(self):
        self.create(is_active=False)
        self.create(sending_datetime=timezone.now() + dt.timedelta(hours=1))
        self.create(recipient="")

        send_email_task()

        self.assertEqual(len(mail.outbox), 0)

    def test_failure_is_logged_and_retried_later(self):
        message = self.create()

        with mock.patch(
            "campaignerapi.tasks.task_email.send_email", side_effect=OSError("down")
        ):
            send_email_task()

        message.refresh_from_db()
        self.assertEqual(message.send_count, 0)
        self.assertGreater(message.next_send_at, timezone.now())
        self.assertEqual(message.send_logs.get().error, "down")

    def test_api_requires_recipient(self):
        response = self.client.post("/messages/", {"subject": "x"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("recipient", response.json())

import os

from django.db import migrations
from django.db.models import F
from django.utils import timezone


def backfill(apps, schema_editor):
    Messages = apps.get_model("campaignerapi", "Messages")
    upcoming = Messages.objects.filter(sending_datetime__gt=timezone.now())
    upcoming.update(
        next_send_at=F("sending_datetime"),
        recipient=os.getenv("DEFAULT_TO_EMAIL", ""),
    )
    # Older messages were already handled by the previous scheduler
    Messages.objects.exclude(sending_datetime__gt=timezone.now()).update(
        is_active=False
    )


class Migration(migrations.Migration):

    dependencies = [
        ("campaignerapi", "0004_scheduling_and_send_log"),
    ]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]

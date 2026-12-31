import csv
import datetime as dt
import logging

from django import forms
from django.conf import settings
from django.contrib import (
    admin,
    messages,
)
from django.contrib.admin.helpers import ActionForm
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import format_html
from django.views.decorators.csrf import csrf_exempt
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.reverse import reverse

from campaignerapi.models import (
    Messages,
    SendLog,
)


class AdminSite(admin.AdminSite):
    pass


admin.site.login = AdminSite().login
admin.autodiscover()


logger = logging.getLogger(__name__)


class SendLogInline(admin.TabularInline):
    model = SendLog
    extra = 0
    can_delete = False
    fields = ("attempted_at", "recipient", "subject", "succeeded", "error")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Messages)
class MessagesAdmin(admin.ModelAdmin):
    list_display = (
        "id", "subject", "recipient", "user", "is_active", "send_count",
        "max_sends", "next_send_at",
    )
    list_filter = ("is_active",)
    inlines = (SendLogInline,)

    def get_readonly_fields(self, request, obj=None):
        fields = ("send_count", "next_send_at")
        if obj and obj.send_count:
            # A past first-send date would otherwise fail validation on edit
            fields += ("sending_datetime",)
        return fields

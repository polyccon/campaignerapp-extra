from rest_framework.serializers import ModelSerializer

from campaignerapi.models import Messages

class MessagesSerializer(ModelSerializer):
    class Meta:
        model = Messages
        fields = (
            "subject", "body", "user", "sending_datetime", "created_at",
            "updated_at", "recipient", "is_active", "max_sends", "send_count",
            "next_send_at",
        )
        read_only_fields = ("send_count", "next_send_at")
        extra_kwargs = {"recipient": {"required": True}}
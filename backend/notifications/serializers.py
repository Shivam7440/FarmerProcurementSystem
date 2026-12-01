from rest_framework import serializers


class NotificationSerializer(serializers.Serializer):
    id = serializers.CharField()
    type = serializers.CharField()
    title = serializers.CharField()
    message = serializers.CharField()
    is_read = serializers.BooleanField()
    metadata = serializers.DictField()
    created_at = serializers.DateTimeField()

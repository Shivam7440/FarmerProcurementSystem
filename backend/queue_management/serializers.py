from rest_framework import serializers


class BookingSerializer(serializers.Serializer):
    id = serializers.CharField()
    farmer_id = serializers.CharField()
    farmer_name = serializers.CharField()
    farmer_phone = serializers.CharField()
    centre_id = serializers.CharField()
    centre_code = serializers.CharField()
    centre_name = serializers.CharField()
    centre_location = serializers.CharField()
    centre_contact = serializers.CharField()
    slot_id = serializers.CharField()
    slot_date = serializers.CharField()
    slot_start_time = serializers.CharField()
    slot_end_time = serializers.CharField()
    booking_date = serializers.CharField()
    token_sequence = serializers.IntegerField()
    token_number = serializers.CharField()
    status = serializers.CharField()
    checked_in_at = serializers.DateTimeField(allow_null=True)
    called_at = serializers.DateTimeField(allow_null=True)
    serving_at = serializers.DateTimeField(allow_null=True)
    completed_at = serializers.DateTimeField(allow_null=True)
    cancelled_at = serializers.DateTimeField(allow_null=True)
    no_show_at = serializers.DateTimeField(allow_null=True)
    cancellation_reason = serializers.CharField()
    procurement_id = serializers.CharField(allow_null=True)
    receipt_number = serializers.CharField(allow_null=True)
    created_at = serializers.DateTimeField()


class BookingCreateSerializer(serializers.Serializer):
    slot_id = serializers.CharField()


class BookingCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')


class QueueSlotActionSerializer(serializers.Serializer):
    slot_id = serializers.CharField()

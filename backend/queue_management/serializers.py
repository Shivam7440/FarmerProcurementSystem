from rest_framework import serializers

from queue_management.models import Booking


class BookingSerializer(serializers.ModelSerializer):
    farmer_name = serializers.CharField(source='farmer.user.full_name', read_only=True)
    farmer_phone = serializers.CharField(source='farmer.user.phone', read_only=True)
    centre_name = serializers.CharField(source='centre.name', read_only=True)
    centre_code = serializers.CharField(source='centre.code', read_only=True)
    centre_location = serializers.CharField(source='centre.location', read_only=True)
    centre_contact = serializers.CharField(source='centre.contact_number', read_only=True)
    slot_date = serializers.DateField(source='slot.date', read_only=True)
    slot_start_time = serializers.TimeField(source='slot.start_time', read_only=True)
    slot_end_time = serializers.TimeField(source='slot.end_time', read_only=True)
    procurement_id = serializers.SerializerMethodField()
    receipt_number = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = [
            'id',
            'farmer_id',
            'farmer_name',
            'farmer_phone',
            'centre_id',
            'centre_code',
            'centre_name',
            'centre_location',
            'centre_contact',
            'slot_id',
            'slot_date',
            'slot_start_time',
            'slot_end_time',
            'booking_date',
            'token_sequence',
            'token_number',
            'status',
            'checked_in_at',
            'called_at',
            'serving_at',
            'completed_at',
            'cancelled_at',
            'no_show_at',
            'cancellation_reason',
            'procurement_id',
            'receipt_number',
            'created_at',
        ]

    def get_procurement_id(self, obj) -> int | None:
        proc = getattr(obj, 'procurement', None)
        return proc.id if proc else None

    def get_receipt_number(self, obj) -> str | None:
        proc = getattr(obj, 'procurement', None)
        return proc.receipt_number if proc else None


class BookingCreateSerializer(serializers.Serializer):
    slot_id = serializers.IntegerField(min_value=1)


class BookingCancelSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')


class QueueSlotActionSerializer(serializers.Serializer):
    slot_id = serializers.IntegerField(min_value=1)

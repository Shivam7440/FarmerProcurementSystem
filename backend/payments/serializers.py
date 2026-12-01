from rest_framework import serializers

from core.constants import PaymentMethod


class PaymentEntrySerializer(serializers.Serializer):
    id = serializers.CharField()
    procurement_id = serializers.CharField()
    receipt_number = serializers.CharField()
    farmer_id = serializers.CharField()
    farmer_name = serializers.CharField()
    centre_id = serializers.CharField()
    centre_name = serializers.CharField()
    crop_name = serializers.CharField()
    procurement_total = serializers.CharField()
    procurement_paid = serializers.CharField()
    procurement_status = serializers.CharField()
    amount = serializers.CharField()
    payment_method = serializers.CharField()
    transaction_id = serializers.CharField(allow_null=True)
    idempotency_key = serializers.CharField(allow_null=True)
    payment_date = serializers.DateTimeField()
    notes = serializers.CharField()
    recorded_by_id = serializers.CharField(allow_null=True)
    recorded_by_name = serializers.CharField()
    created_at = serializers.DateTimeField()


class PaymentCreateSerializer(serializers.Serializer):
    procurement_id = serializers.CharField()
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.CHOICES)
    transaction_id = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    idempotency_key = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    payment_date = serializers.DateTimeField(required=False, allow_null=True)
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')

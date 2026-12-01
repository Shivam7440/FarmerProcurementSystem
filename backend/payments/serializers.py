from rest_framework import serializers

from core.constants import PaymentMethod
from payments.models import PaymentEntry


class PaymentEntrySerializer(serializers.ModelSerializer):
    farmer_name = serializers.CharField(source='farmer.user.full_name', read_only=True)
    centre_name = serializers.CharField(source='centre.name', read_only=True)
    receipt_number = serializers.CharField(source='procurement.receipt_number', read_only=True)
    crop_name = serializers.CharField(source='procurement.crop_name', read_only=True)
    procurement_total = serializers.DecimalField(
        source='procurement.total_amount', max_digits=14, decimal_places=2, read_only=True
    )
    procurement_paid = serializers.DecimalField(
        source='procurement.paid_amount', max_digits=14, decimal_places=2, read_only=True
    )
    procurement_status = serializers.CharField(source='procurement.payment_status', read_only=True)
    recorded_by_name = serializers.CharField(source='recorded_by.full_name', read_only=True, default='System')

    class Meta:
        model = PaymentEntry
        fields = [
            'id',
            'procurement_id',
            'receipt_number',
            'farmer_id',
            'farmer_name',
            'centre_id',
            'centre_name',
            'crop_name',
            'procurement_total',
            'procurement_paid',
            'procurement_status',
            'amount',
            'payment_method',
            'transaction_id',
            'idempotency_key',
            'payment_date',
            'notes',
            'recorded_by_id',
            'recorded_by_name',
            'created_at',
        ]


class PaymentCreateSerializer(serializers.Serializer):
    procurement_id = serializers.IntegerField(min_value=1)
    amount = serializers.DecimalField(max_digits=14, decimal_places=2)
    payment_method = serializers.ChoiceField(choices=PaymentMethod.CHOICES)
    transaction_id = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    idempotency_key = serializers.CharField(max_length=100, required=False, allow_blank=True, allow_null=True)
    payment_date = serializers.DateTimeField(required=False, allow_null=True)
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')

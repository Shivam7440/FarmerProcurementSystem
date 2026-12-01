from rest_framework import serializers

from procurement.models import CropPrice, Procurement, ProcurementCentre, Slot


class ProcurementCentreSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProcurementCentre
        fields = [
            'id',
            'code',
            'name',
            'location',
            'address',
            'district',
            'contact_number',
            'opening_time',
            'closing_time',
            'is_active',
            'created_at',
            'updated_at',
        ]


class CentreCreateSerializer(serializers.Serializer):
    code = serializers.RegexField(regex=r'^[A-Za-z0-9]{2,10}$')
    name = serializers.CharField(max_length=150)
    location = serializers.CharField(max_length=255)
    address = serializers.CharField(required=False, allow_blank=True, default='')
    district = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    contact_number = serializers.RegexField(regex=r'^\d{10,15}$')
    opening_time = serializers.TimeField(required=False, default='08:00')
    closing_time = serializers.TimeField(required=False, default='18:00')
    is_active = serializers.BooleanField(required=False, default=True)


class CentreUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150, required=False)
    location = serializers.CharField(max_length=255, required=False)
    address = serializers.CharField(required=False, allow_blank=True)
    district = serializers.CharField(max_length=120, required=False, allow_blank=True)
    contact_number = serializers.RegexField(regex=r'^\d{10,15}$', required=False)
    opening_time = serializers.TimeField(required=False)
    closing_time = serializers.TimeField(required=False)
    is_active = serializers.BooleanField(required=False)


class SlotSerializer(serializers.ModelSerializer):
    centre_name = serializers.CharField(source='centre.name', read_only=True)
    centre_code = serializers.CharField(source='centre.code', read_only=True)
    centre_location = serializers.CharField(source='centre.location', read_only=True)
    available_count = serializers.IntegerField(read_only=True)
    is_full = serializers.BooleanField(read_only=True)

    class Meta:
        model = Slot
        fields = [
            'id',
            'centre_id',
            'centre_code',
            'centre_name',
            'centre_location',
            'date',
            'start_time',
            'end_time',
            'max_farmers',
            'booked_count',
            'available_count',
            'is_full',
            'max_concurrent_serving',
            'current_token',
            'is_active',
            'created_at',
        ]


class SlotCreateSerializer(serializers.Serializer):
    centre_id = serializers.IntegerField(min_value=1)
    date = serializers.DateField()
    start_time = serializers.TimeField()
    end_time = serializers.TimeField()
    max_farmers = serializers.IntegerField(min_value=1, max_value=500)
    max_concurrent_serving = serializers.IntegerField(min_value=1, max_value=20, required=False, default=1)
    is_active = serializers.BooleanField(required=False, default=True)


class SlotUpdateSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    start_time = serializers.TimeField(required=False)
    end_time = serializers.TimeField(required=False)
    max_farmers = serializers.IntegerField(min_value=1, max_value=500, required=False)
    max_concurrent_serving = serializers.IntegerField(min_value=1, max_value=20, required=False)
    is_active = serializers.BooleanField(required=False)


class CropPriceSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.full_name', read_only=True, default='System')

    class Meta:
        model = CropPrice
        fields = [
            'id',
            'crop_name',
            'unit',
            'price_per_unit',
            'effective_from',
            'notes',
            'created_by_id',
            'created_by_name',
            'created_at',
        ]


class CropPriceCreateSerializer(serializers.Serializer):
    crop_name = serializers.CharField(max_length=80)
    unit = serializers.CharField(max_length=30, required=False, default='Quintal')
    price_per_unit = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=1)
    effective_from = serializers.DateField()
    notes = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')


class ProcurementSerializer(serializers.ModelSerializer):
    farmer_name = serializers.CharField(source='farmer.user.full_name', read_only=True)
    farmer_phone = serializers.CharField(source='farmer.user.phone', read_only=True)
    farmer_village = serializers.CharField(source='farmer.village', read_only=True)
    farmer_district = serializers.CharField(source='farmer.district', read_only=True)
    centre_name = serializers.CharField(source='centre.name', read_only=True)
    centre_code = serializers.CharField(source='centre.code', read_only=True)
    token_number = serializers.CharField(source='booking.token_number', read_only=True, default=None)
    outstanding_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    recorded_by_name = serializers.CharField(source='recorded_by.full_name', read_only=True, default='System')

    class Meta:
        model = Procurement
        fields = [
            'id',
            'receipt_number',
            'booking_id',
            'token_number',
            'is_walk_in',
            'farmer_id',
            'farmer_name',
            'farmer_phone',
            'farmer_village',
            'farmer_district',
            'centre_id',
            'centre_code',
            'centre_name',
            'recorded_by_id',
            'recorded_by_name',
            'crop_name',
            'quantity',
            'unit',
            'reference_price',
            'price_per_unit',
            'total_amount',
            'paid_amount',
            'outstanding_amount',
            'payment_status',
            'quality_notes',
            'procurement_date',
            'created_at',
        ]


class ProcurementCreateSerializer(serializers.Serializer):
    booking_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    is_walk_in = serializers.BooleanField(required=False, default=False)
    farmer_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    centre_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    crop_name = serializers.CharField(max_length=80)
    quantity = serializers.DecimalField(max_digits=12, decimal_places=2)
    unit = serializers.CharField(max_length=30, required=False, default='Quintal')
    price_per_unit = serializers.DecimalField(max_digits=10, decimal_places=2, required=False, allow_null=True)
    quality_notes = serializers.CharField(required=False, allow_blank=True, default='')

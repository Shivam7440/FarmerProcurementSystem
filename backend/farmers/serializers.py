from rest_framework import serializers


class FarmerProfileSerializer(serializers.Serializer):
    id = serializers.CharField()
    user_id = serializers.CharField()
    full_name = serializers.CharField()
    email = serializers.EmailField()
    phone = serializers.CharField()
    is_active = serializers.BooleanField()
    address = serializers.CharField()
    village = serializers.CharField()
    district = serializers.CharField()
    state = serializers.CharField()
    booking_count = serializers.IntegerField(default=0)
    completed_count = serializers.IntegerField(default=0)
    created_at = serializers.DateTimeField()


class FarmerProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False)
    address = serializers.CharField(required=False, allow_blank=True)
    village = serializers.CharField(max_length=120, required=False)
    district = serializers.CharField(max_length=120, required=False)
    state = serializers.CharField(max_length=120, required=False)

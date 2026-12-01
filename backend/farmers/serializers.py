from rest_framework import serializers

from accounts.models import FarmerProfile


class FarmerProfileSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source='user.full_name', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    phone = serializers.CharField(source='user.phone', read_only=True)
    is_active = serializers.BooleanField(source='user.is_active', read_only=True)
    booking_count = serializers.IntegerField(read_only=True, default=0)
    completed_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = FarmerProfile
        fields = [
            'id',
            'user_id',
            'full_name',
            'email',
            'phone',
            'is_active',
            'address',
            'village',
            'district',
            'state',
            'booking_count',
            'completed_count',
            'created_at',
        ]


class FarmerProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False)
    address = serializers.CharField(required=False, allow_blank=True)
    village = serializers.CharField(max_length=120, required=False)
    district = serializers.CharField(max_length=120, required=False)
    state = serializers.CharField(max_length=120, required=False)

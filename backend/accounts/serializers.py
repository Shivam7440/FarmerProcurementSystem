from rest_framework import serializers

from accounts.models import User
from core.constants import Roles


class UserSerializer(serializers.ModelSerializer):
    assigned_centres = serializers.SerializerMethodField()
    farmer_profile = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id',
            'full_name',
            'email',
            'phone',
            'role',
            'is_active',
            'last_login',
            'created_at',
            'assigned_centres',
            'farmer_profile',
        ]

    def get_assigned_centres(self, obj) -> list:
        if obj.role != Roles.STAFF or not hasattr(obj, 'staff_profile'):
            return []
        return [
            {'id': c.id, 'code': c.code, 'name': c.name}
            for c in obj.staff_profile.assigned_centres.all()
        ]

    def get_farmer_profile(self, obj) -> dict | None:
        if obj.role != Roles.FARMER or not hasattr(obj, 'farmer_profile'):
            return None
        fp = obj.farmer_profile
        return {
            'id': fp.id,
            'address': fp.address,
            'village': fp.village,
            'district': fp.district,
            'state': fp.state,
        }


class RegisterSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.RegexField(regex=r'^\d{10,15}$', error_messages={'invalid': 'Phone must be 10-15 digits.'})
    password = serializers.CharField(min_length=6, write_only=True)
    address = serializers.CharField(required=False, allow_blank=True, default='')
    village = serializers.CharField(max_length=120)
    district = serializers.CharField(max_length=120)
    state = serializers.CharField(max_length=120, required=False, default='Punjab')


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField()
    password = serializers.CharField(write_only=True)


class RefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(min_length=6, write_only=True)


class StaffCreateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    phone = serializers.RegexField(regex=r'^\d{10,15}$', error_messages={'invalid': 'Phone must be 10-15 digits.'})
    password = serializers.CharField(min_length=6, write_only=True)
    role = serializers.ChoiceField(choices=[Roles.STAFF, Roles.ADMIN], default=Roles.STAFF)
    centre_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )


class UserStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class StaffCentreAssignSerializer(serializers.Serializer):
    centre_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
    )
    centre_id = serializers.IntegerField(min_value=1, required=False, allow_null=True)

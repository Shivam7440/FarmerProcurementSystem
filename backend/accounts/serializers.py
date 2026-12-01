from rest_framework import serializers

from core.constants import Roles


class UserSerializer(serializers.Serializer):
    id = serializers.CharField()
    full_name = serializers.CharField()
    email = serializers.EmailField()
    phone = serializers.CharField()
    role = serializers.CharField()
    is_active = serializers.BooleanField()
    last_login = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()
    assigned_centres = serializers.ListField(child=serializers.DictField(), default=list)
    farmer_profile = serializers.DictField(allow_null=True)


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
        child=serializers.CharField(),
        required=False,
        default=list,
    )


class UserStatusSerializer(serializers.Serializer):
    is_active = serializers.BooleanField()


class StaffCentreAssignSerializer(serializers.Serializer):
    centre_ids = serializers.ListField(
        child=serializers.CharField(),
        required=False,
    )
    centre_id = serializers.CharField(required=False, allow_null=True, allow_blank=True)

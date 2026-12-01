from django.db import transaction

from accounts.models import FarmerProfile
from core.audit import log_audit
from core.exceptions import NotFoundException
from farmers.serializers import FarmerProfileSerializer, FarmerProfileUpdateSerializer


def get_profile(user):
    profile = FarmerProfile.objects.select_related('user').filter(user=user).first()
    if not profile:
        raise NotFoundException('Farmer profile not found.')
    return FarmerProfileSerializer(profile).data


@transaction.atomic
def update_profile(user, data):
    serializer = FarmerProfileUpdateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    profile = FarmerProfile.objects.select_for_update().select_related('user').filter(user=user).first()
    if not profile:
        raise NotFoundException('Farmer profile not found.')

    if 'full_name' in cleaned:
        user.full_name = cleaned['full_name'].strip()
        user.save(update_fields=['full_name', 'updated_at'])

    for field in ['address', 'village', 'district', 'state']:
        if field in cleaned:
            setattr(profile, field, cleaned[field].strip())
    profile.save()

    log_audit(
        actor=user,
        action='farmer_profile_updated',
        resource_type='farmer_profile',
        resource_id=profile.id,
        details={'updated_fields': list(cleaned.keys())},
    )
    return FarmerProfileSerializer(profile).data

from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import FarmerProfile, StaffProfile, User
from core.constants import Roles
from procurement.models import CropPrice, ProcurementCentre, Slot


@pytest.fixture(autouse=True)
def reset_throttle_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_user(db):
    return User.objects.create_user(
        email='admin@test.in',
        phone='9000000001',
        full_name='Test Admin',
        password='Password123',
        role=Roles.ADMIN,
    )


@pytest.fixture
def centres(db):
    c1 = ProcurementCentre.objects.create(
        code='LDH',
        name='Ludhiana Grain Mandi',
        location='Gill Road, Ludhiana',
        district='Ludhiana',
        contact_number='9815000001',
    )
    c2 = ProcurementCentre.objects.create(
        code='JLD',
        name='Jalandhar Mandi',
        location='GT Road, Jalandhar',
        district='Jalandhar',
        contact_number='9815000002',
    )
    return {'ldh': c1, 'jld': c2}


@pytest.fixture
def staff_ldh(db, centres):
    user = User.objects.create_user(
        email='staff_ldh@test.in',
        phone='9000000002',
        full_name='Staff Ludhiana',
        password='Password123',
        role=Roles.STAFF,
    )
    sp = StaffProfile.objects.create(user=user)
    sp.assigned_centres.add(centres['ldh'])
    return user


@pytest.fixture
def staff_jld(db, centres):
    user = User.objects.create_user(
        email='staff_jld@test.in',
        phone='9000000003',
        full_name='Staff Jalandhar',
        password='Password123',
        role=Roles.STAFF,
    )
    sp = StaffProfile.objects.create(user=user)
    sp.assigned_centres.add(centres['jld'])
    return user


@pytest.fixture
def farmers(db):
    f1_user = User.objects.create_user(
        email='farmer1@test.in',
        phone='9876500001',
        full_name='Gurpreet Singh',
        password='Password123',
        role=Roles.FARMER,
    )
    f1 = FarmerProfile.objects.create(user=f1_user, village='Sahnewal', district='Ludhiana', state='Punjab')

    f2_user = User.objects.create_user(
        email='farmer2@test.in',
        phone='9876500002',
        full_name='Manpreet Kaur',
        password='Password123',
        role=Roles.FARMER,
    )
    f2 = FarmerProfile.objects.create(user=f2_user, village='Phillaur', district='Jalandhar', state='Punjab')
    return {'f1': f1, 'f2': f2}


@pytest.fixture
def crop_prices(db, admin_user):
    today = timezone.localdate()
    return {
        'wheat': CropPrice.objects.create(
            crop_name='Wheat',
            unit='Quintal',
            price_per_unit=Decimal('2275.00'),
            effective_from=today - timedelta(days=30),
            created_by=admin_user,
        ),
    }


@pytest.fixture
def future_slots(db, centres):
    future_date = date.today() + timedelta(days=2)
    s_ldh = Slot.objects.create(
        centre=centres['ldh'],
        date=future_date,
        start_time=time(9, 0),
        end_time=time(11, 0),
        max_farmers=5,
        max_concurrent_serving=1,
    )
    s_jld = Slot.objects.create(
        centre=centres['jld'],
        date=future_date,
        start_time=time(9, 30),
        end_time=time(11, 30),
        max_farmers=5,
        max_concurrent_serving=1,
    )
    return {'ldh': s_ldh, 'jld': s_jld}

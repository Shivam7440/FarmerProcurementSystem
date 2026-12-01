import os
import sys
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import django

BACKEND_DIR = str(Path(__file__).resolve().parent.parent)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

import pytest  # noqa: E402
from django.core.cache import cache  # noqa: E402
from django.utils import timezone  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

from accounts.services import create_user_record  # noqa: E402
from accounts.user import load_user_by_id  # noqa: E402
from core.constants import Roles  # noqa: E402
from core.indexes import ensure_indexes  # noqa: E402
from core.mongo import (  # noqa: E402
    Collections,
    col,
    get_client,
    now_utc,
    parse_oid,
    set_db_name_override,
    to_dec128,
)

TEST_DB_NAME = 'farmer_procurement_test_db'


@pytest.fixture(scope='session', autouse=True)
def use_test_mongo_db():
    from django.conf import settings

    if 'testserver' not in settings.ALLOWED_HOSTS:
        settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, 'testserver']
    set_db_name_override(TEST_DB_NAME)
    get_client().drop_database(TEST_DB_NAME)
    ensure_indexes()
    yield
    get_client().drop_database(TEST_DB_NAME)
    set_db_name_override(None)


@pytest.fixture(autouse=True)
def reset_state_between_tests():
    cache.clear()
    for name in [
        Collections.PAYMENTS,
        Collections.PROCUREMENTS,
        Collections.BOOKINGS,
        Collections.QUEUE_COUNTERS,
        Collections.SLOTS,
        Collections.CROP_PRICES,
        Collections.NOTIFICATIONS,
        Collections.AUDIT_LOGS,
        Collections.TOKEN_BLACKLIST,
        Collections.STAFF,
        Collections.FARMERS,
        Collections.CENTRES,
        Collections.USERS,
    ]:
        col(name).delete_many({})
    ensure_indexes()
    yield
    cache.clear()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_user():
    return create_user_record(
        email='admin@test.in',
        phone='9000000001',
        full_name='Test Admin',
        password='Password123',
        role=Roles.ADMIN,
        is_staff=True,
        is_superuser=True,
    )


@pytest.fixture
def centres():
    now = now_utc()
    r1 = col(Collections.CENTRES).insert_one({
        'code': 'LDH',
        'name': 'Ludhiana Grain Mandi',
        'name_lower': 'ludhiana grain mandi',
        'location': 'Gill Road, Ludhiana',
        'address': '',
        'district': 'Ludhiana',
        'contact_number': '9815000001',
        'opening_time': '08:00:00',
        'closing_time': '18:00:00',
        'is_active': True,
        'created_at': now,
        'updated_at': now,
    })
    r2 = col(Collections.CENTRES).insert_one({
        'code': 'JLD',
        'name': 'Jalandhar Mandi',
        'name_lower': 'jalandhar mandi',
        'location': 'GT Road, Jalandhar',
        'address': '',
        'district': 'Jalandhar',
        'contact_number': '9815000002',
        'opening_time': '08:00:00',
        'closing_time': '18:00:00',
        'is_active': True,
        'created_at': now,
        'updated_at': now,
    })
    return {
        'ldh': SimpleNamespace(id=str(r1.inserted_id), _id=r1.inserted_id, code='LDH'),
        'jld': SimpleNamespace(id=str(r2.inserted_id), _id=r2.inserted_id, code='JLD'),
    }


@pytest.fixture
def staff_ldh(centres):
    user = create_user_record(
        email='staff_ldh@test.in',
        phone='9000000002',
        full_name='Staff Ludhiana',
        password='Password123',
        role=Roles.STAFF,
        is_staff=True,
    )
    now = now_utc()
    col(Collections.STAFF).insert_one({
        'user_id': user._id,
        'assigned_centre_ids': [centres['ldh']._id],
        'created_at': now,
        'updated_at': now,
    })
    return load_user_by_id(user.id)


@pytest.fixture
def staff_jld(centres):
    user = create_user_record(
        email='staff_jld@test.in',
        phone='9000000003',
        full_name='Staff Jalandhar',
        password='Password123',
        role=Roles.STAFF,
        is_staff=True,
    )
    now = now_utc()
    col(Collections.STAFF).insert_one({
        'user_id': user._id,
        'assigned_centre_ids': [centres['jld']._id],
        'created_at': now,
        'updated_at': now,
    })
    return load_user_by_id(user.id)


@pytest.fixture
def farmers():
    now = now_utc()
    u1 = create_user_record(
        email='farmer1@test.in',
        phone='9876500001',
        full_name='Gurpreet Singh',
        password='Password123',
        role=Roles.FARMER,
    )
    fp1 = col(Collections.FARMERS).insert_one({
        'user_id': u1._id,
        'address': '',
        'village': 'Sahnewal',
        'district': 'Ludhiana',
        'state': 'Punjab',
        'created_at': now,
        'updated_at': now,
    })

    u2 = create_user_record(
        email='farmer2@test.in',
        phone='9876500002',
        full_name='Manpreet Kaur',
        password='Password123',
        role=Roles.FARMER,
    )
    fp2 = col(Collections.FARMERS).insert_one({
        'user_id': u2._id,
        'address': '',
        'village': 'Phillaur',
        'district': 'Jalandhar',
        'state': 'Punjab',
        'created_at': now,
        'updated_at': now,
    })

    return {
        'f1': SimpleNamespace(id=str(fp1.inserted_id), _id=fp1.inserted_id, user=load_user_by_id(u1.id)),
        'f2': SimpleNamespace(id=str(fp2.inserted_id), _id=fp2.inserted_id, user=load_user_by_id(u2.id)),
    }


@pytest.fixture
def crop_prices(admin_user):
    today = timezone.localdate()
    now = now_utc()
    eff_str = (today - timedelta(days=30)).isoformat()
    res = col(Collections.CROP_PRICES).insert_one({
        'crop_name': 'Wheat',
        'crop_name_lower': 'wheat',
        'unit': 'Quintal',
        'unit_lower': 'quintal',
        'price_per_unit': to_dec128(Decimal('2275.00')),
        'effective_from': eff_str,
        'notes': '',
        'created_by_id': parse_oid(admin_user.id),
        'created_at': now,
        'updated_at': now,
    })
    return {'wheat': SimpleNamespace(id=str(res.inserted_id))}


@pytest.fixture
def future_slots(centres):
    future_date_str = (date.today() + timedelta(days=2)).isoformat()
    now = now_utc()
    s1 = col(Collections.SLOTS).insert_one({
        'centre_id': centres['ldh']._id,
        'date': future_date_str,
        'start_time': time(9, 0).strftime('%H:%M:%S'),
        'end_time': time(11, 0).strftime('%H:%M:%S'),
        'max_farmers': 5,
        'booked_count': 0,
        'next_token_seq': 0,
        'max_concurrent_serving': 1,
        'current_token': None,
        'is_active': True,
        'created_at': now,
        'updated_at': now,
    })
    s2 = col(Collections.SLOTS).insert_one({
        'centre_id': centres['jld']._id,
        'date': future_date_str,
        'start_time': time(9, 30).strftime('%H:%M:%S'),
        'end_time': time(11, 30).strftime('%H:%M:%S'),
        'max_farmers': 5,
        'booked_count': 0,
        'next_token_seq': 0,
        'max_concurrent_serving': 1,
        'current_token': None,
        'is_active': True,
        'created_at': now,
        'updated_at': now,
    })
    return {
        'ldh': SimpleNamespace(id=str(s1.inserted_id), _id=s1.inserted_id),
        'jld': SimpleNamespace(id=str(s2.inserted_id), _id=s2.inserted_id),
    }

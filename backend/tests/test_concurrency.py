from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta
from decimal import Decimal
from types import SimpleNamespace

from accounts.services import create_user_record
from accounts.user import load_user_by_id
from core.constants import BookingStatus, PaymentMethod, Roles
from core.exceptions import ConflictException
from core.mongo import Collections, col, now_utc, parse_oid, to_dec128
from payments.services import record_payment_entry
from procurement.services import create_procurement
from queue_management.services import call_next, check_in_booking, create_booking


def _make_farmer(idx):
    u = create_user_record(
        email=f'conc_farmer_{idx}@test.in',
        phone=f'99887700{idx:02d}',
        full_name=f'Concurrent Farmer {idx}',
        password='Password123',
        role=Roles.FARMER,
    )
    now = now_utc()
    res = col(Collections.FARMERS).insert_one({
        'user_id': u._id,
        'address': '',
        'village': 'Sahnewal',
        'district': 'Ludhiana',
        'state': 'Punjab',
        'created_at': now,
        'updated_at': now,
    })
    return SimpleNamespace(id=str(res.inserted_id), user=load_user_by_id(u.id))


def test_concurrent_last_seat_booking_allows_only_one_winner():
    now = now_utc()
    c_res = col(Collections.CENTRES).insert_one({
        'code': 'CLD',
        'name': 'Conc Centre',
        'name_lower': 'conc centre',
        'location': 'Ludhiana',
        'address': '',
        'district': 'Ludhiana',
        'contact_number': '9815000999',
        'opening_time': '08:00:00',
        'closing_time': '18:00:00',
        'is_active': True,
        'created_at': now,
        'updated_at': now,
    })
    s_res = col(Collections.SLOTS).insert_one({
        'centre_id': c_res.inserted_id,
        'date': (date.today() + timedelta(days=3)).isoformat(),
        'start_time': time(9, 0).strftime('%H:%M:%S'),
        'end_time': time(11, 0).strftime('%H:%M:%S'),
        'max_farmers': 1,
        'booked_count': 0,
        'next_token_seq': 0,
        'max_concurrent_serving': 1,
        'current_token': None,
        'is_active': True,
        'created_at': now,
        'updated_at': now,
    })
    slot_id = str(s_res.inserted_id)
    farmers = [_make_farmer(i) for i in range(6)]

    def attempt(farmer_profile):
        try:
            res = create_booking(farmer_profile.user, {'slot_id': slot_id})
            return ('ok', res['token_number'])
        except ConflictException as exc:
            return ('conflict', exc.message)

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(attempt, farmers))

    successes = [o for o in outcomes if o[0] == 'ok']
    conflicts = [o for o in outcomes if o[0] == 'conflict']

    assert len(successes) == 1
    assert len(conflicts) == 5
    slot_doc = col(Collections.SLOTS).find_one({'_id': s_res.inserted_id})
    assert slot_doc['booked_count'] == 1
    assert col(Collections.BOOKINGS).count_documents({'slot_id': s_res.inserted_id}) == 1


def test_concurrent_call_next_never_calls_same_farmer_twice():
    now = now_utc()
    c_res = col(Collections.CENTRES).insert_one({
        'code': 'CQN',
        'name': 'Queue Conc Centre',
        'name_lower': 'queue conc centre',
        'location': 'Ludhiana',
        'address': '',
        'district': 'Ludhiana',
        'contact_number': '9815000888',
        'opening_time': '08:00:00',
        'closing_time': '18:00:00',
        'is_active': True,
        'created_at': now,
        'updated_at': now,
    })

    s1_u = create_user_record(
        email='cstaff1@test.in', phone='9000008001', full_name='Staff 1', password='Password123', role=Roles.STAFF
    )
    col(Collections.STAFF).insert_one({'user_id': s1_u._id, 'assigned_centre_ids': [c_res.inserted_id], 'created_at': now, 'updated_at': now})
    staff1 = load_user_by_id(s1_u.id)

    s2_u = create_user_record(
        email='cstaff2@test.in', phone='9000008002', full_name='Staff 2', password='Password123', role=Roles.STAFF
    )
    col(Collections.STAFF).insert_one({'user_id': s2_u._id, 'assigned_centre_ids': [c_res.inserted_id], 'created_at': now, 'updated_at': now})
    staff2 = load_user_by_id(s2_u.id)

    s_res = col(Collections.SLOTS).insert_one({
        'centre_id': c_res.inserted_id,
        'date': (date.today() + timedelta(days=4)).isoformat(),
        'start_time': time(9, 0).strftime('%H:%M:%S'),
        'end_time': time(11, 0).strftime('%H:%M:%S'),
        'max_farmers': 5,
        'booked_count': 0,
        'next_token_seq': 0,
        'max_concurrent_serving': 2,
        'current_token': None,
        'is_active': True,
        'created_at': now,
        'updated_at': now,
    })
    slot_id = str(s_res.inserted_id)

    f1 = _make_farmer(10)
    f2 = _make_farmer(11)
    b1 = create_booking(f1.user, {'slot_id': slot_id})
    b2 = create_booking(f2.user, {'slot_id': slot_id})
    check_in_booking(b1['id'], f1.user)
    check_in_booking(b2['id'], f2.user)

    def attempt_call(staff_user):
        try:
            res = call_next(slot_id, staff_user)
            return ('ok', res['id'])
        except ConflictException as exc:
            return ('conflict', exc.message)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(attempt_call, [staff1, staff2]))

    called_ids = [o[1] for o in outcomes if o[0] == 'ok']
    assert len(called_ids) == 2
    assert len(set(called_ids)) == 2
    assert col(Collections.BOOKINGS).count_documents({'slot_id': s_res.inserted_id, 'status': BookingStatus.CALLED}) == 2


def test_concurrent_duplicate_payment_rejected():
    now = now_utc()
    c_res = col(Collections.CENTRES).insert_one({
        'code': 'CPY',
        'name': 'Pay Conc Centre',
        'name_lower': 'pay conc centre',
        'location': 'Ludhiana',
        'address': '',
        'district': 'Ludhiana',
        'contact_number': '9815000777',
        'opening_time': '08:00:00',
        'closing_time': '18:00:00',
        'is_active': True,
        'created_at': now,
        'updated_at': now,
    })
    staff_u = create_user_record(
        email='cpaystaff@test.in', phone='9000007001', full_name='Pay Staff', password='Password123', role=Roles.STAFF
    )
    col(Collections.STAFF).insert_one({'user_id': staff_u._id, 'assigned_centre_ids': [c_res.inserted_id], 'created_at': now, 'updated_at': now})
    staff = load_user_by_id(staff_u.id)

    farmer = _make_farmer(20)
    col(Collections.CROP_PRICES).insert_one({
        'crop_name': 'Wheat',
        'crop_name_lower': 'wheat',
        'unit': 'Quintal',
        'unit_lower': 'quintal',
        'price_per_unit': to_dec128(Decimal('2200.00')),
        'effective_from': (date.today() - timedelta(days=10)).isoformat(),
        'notes': '',
        'created_by_id': None,
        'created_at': now,
        'updated_at': now,
    })
    proc = create_procurement(
        {
            'is_walk_in': True,
            'farmer_id': farmer.id,
            'centre_id': str(c_res.inserted_id),
            'crop_name': 'Wheat',
            'quantity': '10.00',
            'unit': 'Quintal',
        },
        staff,
    )

    def attempt_pay(idx):
        try:
            res = record_payment_entry(
                {
                    'procurement_id': proc['id'],
                    'amount': '22000.00',
                    'payment_method': PaymentMethod.UPI,
                    'transaction_id': f'CONC-TXN-{idx}',
                },
                staff,
            )
            return ('ok', res['id'])
        except ConflictException as exc:
            return ('conflict', exc.message)

    with ThreadPoolExecutor(max_workers=3) as pool:
        outcomes = list(pool.map(attempt_pay, [1, 2, 3]))

    successes = [o for o in outcomes if o[0] == 'ok']
    conflicts = [o for o in outcomes if o[0] == 'conflict']

    assert len(successes) == 1
    assert len(conflicts) == 2
    assert col(Collections.PAYMENTS).count_documents({'procurement_id': parse_oid(proc['id'])}) == 1

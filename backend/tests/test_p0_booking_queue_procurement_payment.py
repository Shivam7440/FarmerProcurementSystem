from datetime import date, time, timedelta
from decimal import Decimal

from django.utils import timezone

from accounts.services import issue_tokens_for_user
from core.constants import BookingStatus
from core.mongo import Collections, col, now_utc, parse_oid


def _auth(client, user):
    tokens = issue_tokens_for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")


def test_slot_overlap_and_past_slot_guards(api_client, staff_ldh, farmers, centres):
    _auth(api_client, staff_ldh)
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    r1 = api_client.post('/api/v1/slots/', {
        'centre_id': centres['ldh'].id,
        'date': tomorrow,
        'start_time': '09:00',
        'end_time': '11:00',
        'max_farmers': 3,
    }, format='json')
    assert r1.status_code == 201

    overlap = api_client.post('/api/v1/slots/', {
        'centre_id': centres['ldh'].id,
        'date': tomorrow,
        'start_time': '10:00',
        'end_time': '12:00',
        'max_farmers': 3,
    }, format='json')
    assert overlap.status_code == 409

    now = now_utc()
    past_res = col(Collections.SLOTS).insert_one({
        'centre_id': centres['ldh']._id,
        'date': (date.today() - timedelta(days=1)).isoformat(),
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
    _auth(api_client, farmers['f1'].user)
    past_book = api_client.post('/api/v1/bookings/', {'slot_id': str(past_res.inserted_id)}, format='json')
    assert past_book.status_code == 409


def test_full_end_to_end_booking_queue_procurement_and_installment_payments(
    api_client, admin_user, staff_ldh, farmers, future_slots, crop_prices
):
    slot_ldh = future_slots['ldh']
    slot_jld = future_slots['jld']

    _auth(api_client, farmers['f1'].user)
    b1_res = api_client.post('/api/v1/bookings/', {'slot_id': slot_ldh.id}, format='json')
    assert b1_res.status_code == 201
    b1 = b1_res.json()['data']
    assert b1['status'] == BookingStatus.CONFIRMED
    assert b1['token_number'].startswith('LDH-')
    assert b1['token_number'].endswith('-001')

    overlap_book = api_client.post('/api/v1/bookings/', {'slot_id': slot_jld.id}, format='json')
    assert overlap_book.status_code == 409

    dup_book = api_client.post('/api/v1/bookings/', {'slot_id': slot_ldh.id}, format='json')
    assert dup_book.status_code == 409

    _auth(api_client, farmers['f2'].user)
    b2_res = api_client.post('/api/v1/bookings/', {'slot_id': slot_ldh.id}, format='json')
    assert b2_res.status_code == 201
    b2 = b2_res.json()['data']
    assert b2['token_number'].endswith('-002')

    _auth(api_client, farmers['f1'].user)
    ci_res = api_client.post(f"/api/v1/bookings/{b1['id']}/check-in/", {}, format='json')
    assert ci_res.status_code == 200
    assert ci_res.json()['data']['status'] == BookingStatus.WAITING

    _auth(api_client, farmers['f2'].user)
    assert api_client.post(f"/api/v1/bookings/{b2['id']}/check-in/", {}, format='json').status_code == 200

    _auth(api_client, staff_ldh)
    call1 = api_client.post('/api/v1/queue/call-next/', {'slot_id': slot_ldh.id}, format='json')
    assert call1.status_code == 200
    assert call1.json()['data']['id'] == b1['id']
    assert call1.json()['data']['status'] == BookingStatus.CALLED

    call_conflict = api_client.post('/api/v1/queue/call-next/', {'slot_id': slot_ldh.id}, format='json')
    assert call_conflict.status_code == 409

    premature_proc = api_client.post('/api/v1/procurement/', {
        'booking_id': b1['id'],
        'crop_name': 'Wheat',
        'quantity': '10.00',
        'unit': 'Quintal',
    }, format='json')
    assert premature_proc.status_code == 409

    serve_res = api_client.post(f"/api/v1/queue/{b1['id']}/serve/", {}, format='json')
    assert serve_res.status_code == 200
    assert serve_res.json()['data']['status'] == BookingStatus.SERVING

    proc_res = api_client.post('/api/v1/procurement/', {
        'booking_id': b1['id'],
        'crop_name': 'Wheat',
        'quantity': '10.00',
        'unit': 'Quintal',
    }, format='json')
    assert proc_res.status_code == 201
    proc = proc_res.json()['data']
    assert Decimal(proc['total_amount']) == Decimal('22750.00')
    assert proc['receipt_number'].startswith('RCP-LDH-')
    assert col(Collections.BOOKINGS).find_one({'_id': parse_oid(b1['id'])})['status'] == BookingStatus.COMPLETED

    call2 = api_client.post('/api/v1/queue/call-next/', {'slot_id': slot_ldh.id}, format='json')
    assert call2.status_code == 200
    assert call2.json()['data']['id'] == b2['id']
    noshow = api_client.post(f"/api/v1/queue/{b2['id']}/no-show/", {}, format='json')
    assert noshow.status_code == 200
    assert noshow.json()['data']['status'] == BookingStatus.NO_SHOW

    p1 = api_client.post('/api/v1/payments/', {
        'procurement_id': proc['id'],
        'amount': '10000.00',
        'payment_method': 'upi',
        'transaction_id': 'UPI-1001',
        'idempotency_key': 'idem-1',
    }, format='json')
    assert p1.status_code == 201
    assert p1.json()['data']['procurement_status'] == 'partial'

    dup_idem = api_client.post('/api/v1/payments/', {
        'procurement_id': proc['id'],
        'amount': '1000.00',
        'payment_method': 'cash',
        'idempotency_key': 'idem-1',
    }, format='json')
    assert dup_idem.status_code == 409

    overpay = api_client.post('/api/v1/payments/', {
        'procurement_id': proc['id'],
        'amount': '15000.00',
        'payment_method': 'cash',
    }, format='json')
    assert overpay.status_code == 409

    zero_pay = api_client.post('/api/v1/payments/', {
        'procurement_id': proc['id'],
        'amount': '0.00',
        'payment_method': 'cash',
    }, format='json')
    assert zero_pay.status_code == 400

    p2 = api_client.post('/api/v1/payments/', {
        'procurement_id': proc['id'],
        'amount': '12750.00',
        'payment_method': 'bank_transfer',
        'transaction_id': 'NEFT-2002',
    }, format='json')
    assert p2.status_code == 201
    assert p2.json()['data']['procurement_status'] == 'paid'

    _auth(api_client, farmers['f1'].user)
    receipt_res = api_client.get(f"/api/v1/procurement/{proc['id']}/receipt/")
    assert receipt_res.status_code == 200
    assert len(receipt_res.json()['data']['payments']) == 2

    notif_res = api_client.get('/api/v1/notifications/')
    assert notif_res.status_code == 200
    assert notif_res.json()['data']['unread_count'] >= 3


def test_cancellation_cutoff_enforced_for_farmer(api_client, staff_ldh, farmers, centres):
    now = timezone.localtime()
    soon_start = (now + timedelta(minutes=30)).time()
    soon_end = (now + timedelta(minutes=90)).time()
    if soon_end <= soon_start:
        return
    now_dt = now_utc()
    slot_res = col(Collections.SLOTS).insert_one({
        'centre_id': centres['ldh']._id,
        'date': now.date().isoformat(),
        'start_time': soon_start.strftime('%H:%M:%S'),
        'end_time': soon_end.strftime('%H:%M:%S'),
        'max_farmers': 3,
        'booked_count': 0,
        'next_token_seq': 0,
        'max_concurrent_serving': 1,
        'current_token': None,
        'is_active': True,
        'created_at': now_dt,
        'updated_at': now_dt,
    })
    _auth(api_client, farmers['f1'].user)
    b = api_client.post('/api/v1/bookings/', {'slot_id': str(slot_res.inserted_id)}, format='json').json()['data']
    cancel_farmer = api_client.put(f"/api/v1/bookings/{b['id']}/cancel/", {'reason': 'Late'}, format='json')
    assert cancel_farmer.status_code == 409

    _auth(api_client, staff_ldh)
    cancel_staff = api_client.put(f"/api/v1/bookings/{b['id']}/cancel/", {'reason': 'Staff override'}, format='json')
    assert cancel_staff.status_code == 200
    assert cancel_staff.json()['data']['status'] == BookingStatus.CANCELLED


def test_swagger_and_schema_endpoints_load_and_db_health_reports_mongodb(api_client):
    assert api_client.get('/api/schema/').status_code == 200
    assert api_client.get('/api/docs/').status_code == 200
    db_res = api_client.get('/api/v1/db-health/')
    assert db_res.status_code == 200
    assert db_res.json()['data']['engine'] == 'mongodb'

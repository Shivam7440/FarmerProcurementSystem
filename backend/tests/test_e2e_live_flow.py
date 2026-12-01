from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from rest_framework.test import APIClient

from accounts.services import create_user_record
from config.asgi import application
from core.constants import Roles
from core.mongo import Collections, col, now_utc, to_dec128


@pytest.mark.asyncio
async def test_complete_e2e_farmer_staff_admin_realtime_flow():
    def setup_world():
        now = now_utc()
        admin = create_user_record(
            email='e2e_admin@test.in',
            phone='9000090001',
            full_name='E2E Admin',
            password='Password123',
            role=Roles.ADMIN,
        )
        c_res = col(Collections.CENTRES).insert_one({
            'code': 'E2E',
            'name': 'E2E Patiala Mandi',
            'name_lower': 'e2e patiala mandi',
            'location': 'Sirhind Rd',
            'address': '',
            'district': 'Patiala',
            'contact_number': '9815090001',
            'opening_time': '08:00:00',
            'closing_time': '18:00:00',
            'is_active': True,
            'created_at': now,
            'updated_at': now,
        })
        staff = create_user_record(
            email='e2e_staff@test.in',
            phone='9000090002',
            full_name='E2E Staff',
            password='Password123',
            role=Roles.STAFF,
        )
        col(Collections.STAFF).insert_one({
            'user_id': staff._id,
            'assigned_centre_ids': [c_res.inserted_id],
            'created_at': now,
            'updated_at': now,
        })
        col(Collections.CROP_PRICES).insert_one({
            'crop_name': 'Wheat',
            'crop_name_lower': 'wheat',
            'unit': 'Quintal',
            'unit_lower': 'quintal',
            'price_per_unit': to_dec128(Decimal('2275.00')),
            'effective_from': (date.today() - timedelta(days=5)).isoformat(),
            'notes': '',
            'created_by_id': None,
            'created_at': now,
            'updated_at': now,
        })
        s_res = col(Collections.SLOTS).insert_one({
            'centre_id': c_res.inserted_id,
            'date': (date.today() + timedelta(days=1)).isoformat(),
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
        return admin, str(c_res.inserted_id), staff, str(s_res.inserted_id)

    admin, centre_id, staff, slot_id = await database_sync_to_async(setup_world)()

    farmer_client = APIClient()
    staff_client = APIClient()
    admin_client = APIClient()

    reg_res = await database_sync_to_async(farmer_client.post)(
        '/api/v1/auth/register/',
        {
            'full_name': 'E2E Farmer',
            'email': 'e2e_farmer@test.in',
            'phone': '9876590001',
            'password': 'Password123',
            'village': 'Nabha',
            'district': 'Patiala',
        },
        format='json',
    )
    assert reg_res.status_code == 201
    farmer_token = reg_res.json()['data']['tokens']['access']
    farmer_client.credentials(HTTP_AUTHORIZATION=f'Bearer {farmer_token}')

    centres_res = await database_sync_to_async(farmer_client.get)('/api/v1/centres/active/')
    assert centres_res.status_code == 200
    assert any(c['id'] == centre_id for c in centres_res.json()['data']['centres'])

    book_res = await database_sync_to_async(farmer_client.post)(
        '/api/v1/bookings/', {'slot_id': slot_id}, format='json'
    )
    assert book_res.status_code == 201
    booking = book_res.json()['data']
    assert booking['token_number'].startswith('E2E-')

    ci_res = await database_sync_to_async(farmer_client.post)(
        f"/api/v1/bookings/{booking['id']}/check-in/", {}, format='json'
    )
    assert ci_res.status_code == 200

    q_comm = WebsocketCommunicator(application, f'/ws/v1/queue/{slot_id}/?token={farmer_token}')
    connected, _ = await q_comm.connect()
    assert connected
    snap = await q_comm.receive_json_from()
    assert snap['data']['waiting_count'] == 1

    staff_login = await database_sync_to_async(staff_client.post)(
        '/api/v1/auth/staff-login/', {'identifier': staff.email, 'password': 'Password123'}, format='json'
    )
    assert staff_login.status_code == 200
    staff_client.credentials(HTTP_AUTHORIZATION=f"Bearer {staff_login.json()['data']['tokens']['access']}")

    call_res = await database_sync_to_async(staff_client.post)(
        '/api/v1/queue/call-next/', {'slot_id': slot_id}, format='json'
    )
    assert call_res.status_code == 200

    ws_events = [await q_comm.receive_json_from(), await q_comm.receive_json_from()]
    assert {e['type'] for e in ws_events} == {'queue_updated', 'booking_called'}

    serve_res = await database_sync_to_async(staff_client.post)(
        f"/api/v1/queue/{booking['id']}/serve/", {}, format='json'
    )
    assert serve_res.status_code == 200

    proc_res = await database_sync_to_async(staff_client.post)(
        '/api/v1/procurement/',
        {'booking_id': booking['id'], 'crop_name': 'Wheat', 'quantity': '12.00', 'unit': 'Quintal'},
        format='json',
    )
    assert proc_res.status_code == 201
    proc = proc_res.json()['data']
    assert Decimal(proc['total_amount']) == Decimal('27300.00')

    pay_res = await database_sync_to_async(staff_client.post)(
        '/api/v1/payments/',
        {'procurement_id': proc['id'], 'amount': '27300.00', 'payment_method': 'upi', 'transaction_id': 'E2E-UPI-1'},
        format='json',
    )
    assert pay_res.status_code == 201

    receipt_res = await database_sync_to_async(farmer_client.get)(f"/api/v1/procurement/{proc['id']}/receipt/")
    assert receipt_res.status_code == 200
    assert receipt_res.json()['data']['payment_status'] == 'paid'

    admin_login = await database_sync_to_async(admin_client.post)(
        '/api/v1/auth/staff-login/', {'identifier': admin.email, 'password': 'Password123'}, format='json'
    )
    admin_client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_login.json()['data']['tokens']['access']}")
    rep_res = await database_sync_to_async(admin_client.get)('/api/v1/farmers/reports/')
    assert rep_res.status_code == 200
    assert Decimal(rep_res.json()['data']['procurement_summary']['total_value']) >= Decimal('27300.00')

    await q_comm.disconnect()

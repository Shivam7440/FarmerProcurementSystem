from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.db import connections
from rest_framework.test import APIClient

from accounts.models import StaffProfile, User
from config.asgi import application
from core.constants import Roles
from procurement.models import CropPrice, ProcurementCentre, Slot


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_complete_e2e_farmer_staff_admin_realtime_flow():
    def setup_world():
        admin = User.objects.create_user(
            email='e2e_admin@test.in', phone='9000090001', full_name='E2E Admin', password='Password123', role=Roles.ADMIN
        )
        centre = ProcurementCentre.objects.create(
            code='E2E', name='E2E Patiala Mandi', location='Sirhind Rd', district='Patiala', contact_number='9815090001'
        )
        staff = User.objects.create_user(
            email='e2e_staff@test.in', phone='9000090002', full_name='E2E Staff', password='Password123', role=Roles.STAFF
        )
        sp = StaffProfile.objects.create(user=staff)
        sp.assigned_centres.add(centre)
        CropPrice.objects.create(
            crop_name='Wheat', unit='Quintal', price_per_unit=Decimal('2275.00'), effective_from=date.today() - timedelta(days=5)
        )
        slot = Slot.objects.create(
            centre=centre,
            date=date.today() + timedelta(days=1),
            start_time=time(9, 0),
            end_time=time(11, 0),
            max_farmers=5,
        )
        return admin, centre, staff, slot

    admin, centre, staff, slot = await database_sync_to_async(setup_world)()

    farmer_client = APIClient()
    staff_client = APIClient()
    admin_client = APIClient()

    # 1. Farmer registers -> logs in -> selects centre -> books slot -> receives token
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
    assert any(c['id'] == centre.id for c in centres_res.json()['data']['centres'])

    book_res = await database_sync_to_async(farmer_client.post)(
        '/api/v1/bookings/', {'slot_id': slot.id}, format='json'
    )
    assert book_res.status_code == 201
    booking = book_res.json()['data']
    assert booking['token_number'].startswith('E2E-')

    # Check in so farmer enters waiting queue
    ci_res = await database_sync_to_async(farmer_client.post)(f"/api/v1/bookings/{booking['id']}/check-in/", {}, format='json')
    assert ci_res.status_code == 200

    # 2. Farmer opens WebSocket live queue + notification sockets
    q_comm = WebsocketCommunicator(application, f'/ws/v1/queue/{slot.id}/?token={farmer_token}')
    connected, _ = await q_comm.connect()
    assert connected
    snap = await q_comm.receive_json_from()
    assert snap['data']['waiting_count'] == 1

    # 3. Staff logs in -> calls next -> farmer screen receives real-time update
    staff_login = await database_sync_to_async(staff_client.post)(
        '/api/v1/auth/staff-login/', {'identifier': staff.email, 'password': 'Password123'}, format='json'
    )
    assert staff_login.status_code == 200
    staff_client.credentials(HTTP_AUTHORIZATION=f"Bearer {staff_login.json()['data']['tokens']['access']}")

    call_res = await database_sync_to_async(staff_client.post)(
        '/api/v1/queue/call-next/', {'slot_id': slot.id}, format='json'
    )
    assert call_res.status_code == 200

    ws_events = [await q_comm.receive_json_from(), await q_comm.receive_json_from()]
    assert {e['type'] for e in ws_events} == {'queue_updated', 'booking_called'}

    # 4. Staff marks serving -> records procurement -> records payment
    serve_res = await database_sync_to_async(staff_client.post)(f"/api/v1/queue/{booking['id']}/serve/", {}, format='json')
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

    # 5. Farmer sees procurement, payment history, and receipt
    receipt_res = await database_sync_to_async(farmer_client.get)(f"/api/v1/procurement/{proc['id']}/receipt/")
    assert receipt_res.status_code == 200
    assert receipt_res.json()['data']['payment_status'] == 'paid'

    # 6. Admin analytics reflects new data
    admin_login = await database_sync_to_async(admin_client.post)(
        '/api/v1/auth/staff-login/', {'identifier': admin.email, 'password': 'Password123'}, format='json'
    )
    admin_client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_login.json()['data']['tokens']['access']}")
    rep_res = await database_sync_to_async(admin_client.get)('/api/v1/farmers/reports/')
    assert rep_res.status_code == 200
    assert Decimal(rep_res.json()['data']['procurement_summary']['total_value']) >= Decimal('27300.00')

    await q_comm.disconnect()
    await database_sync_to_async(connections.close_all)()

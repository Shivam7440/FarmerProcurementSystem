from concurrent.futures import ThreadPoolExecutor
from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from django.db import close_old_connections, connections

from accounts.models import FarmerProfile, StaffProfile, User
from core.constants import BookingStatus, PaymentMethod, Roles
from core.exceptions import ConflictException
from payments.models import PaymentEntry
from payments.services import record_payment_entry
from procurement.models import CropPrice, ProcurementCentre, Slot
from procurement.services import create_procurement
from queue_management.models import Booking
from queue_management.services import call_next, check_in_booking, create_booking


def _make_farmer(idx):
    u = User.objects.create_user(
        email=f'conc_farmer_{idx}@test.in',
        phone=f'99887700{idx:02d}',
        full_name=f'Concurrent Farmer {idx}',
        password='Password123',
        role=Roles.FARMER,
    )
    return FarmerProfile.objects.create(user=u, village='Sahnewal', district='Ludhiana', state='Punjab')


@pytest.mark.django_db(transaction=True)
def test_concurrent_last_seat_booking_allows_only_one_winner():
    centre = ProcurementCentre.objects.create(
        code='CLD', name='Conc Centre', location='Ludhiana', district='Ludhiana', contact_number='9815000999'
    )
    slot = Slot.objects.create(
        centre=centre,
        date=date.today() + timedelta(days=3),
        start_time=time(9, 0),
        end_time=time(11, 0),
        max_farmers=1,
    )
    farmers = [_make_farmer(i) for i in range(6)]

    def attempt(farmer_profile):
        close_old_connections()
        try:
            res = create_booking(farmer_profile.user, {'slot_id': slot.id})
            return ('ok', res['token_number'])
        except ConflictException as exc:
            return ('conflict', exc.message)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(attempt, farmers))

    successes = [o for o in outcomes if o[0] == 'ok']
    conflicts = [o for o in outcomes if o[0] == 'conflict']

    assert len(successes) == 1
    assert len(conflicts) == 5
    slot.refresh_from_db()
    assert slot.booked_count == 1
    assert Booking.objects.filter(slot=slot).count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_call_next_never_calls_same_farmer_twice():
    centre = ProcurementCentre.objects.create(
        code='CQN', name='Queue Conc Centre', location='Ludhiana', district='Ludhiana', contact_number='9815000888'
    )
    staff1 = User.objects.create_user(
        email='cstaff1@test.in', phone='9000008001', full_name='Staff 1', password='Password123', role=Roles.STAFF
    )
    sp1 = StaffProfile.objects.create(user=staff1)
    sp1.assigned_centres.add(centre)

    staff2 = User.objects.create_user(
        email='cstaff2@test.in', phone='9000008002', full_name='Staff 2', password='Password123', role=Roles.STAFF
    )
    sp2 = StaffProfile.objects.create(user=staff2)
    sp2.assigned_centres.add(centre)

    slot = Slot.objects.create(
        centre=centre,
        date=date.today() + timedelta(days=4),
        start_time=time(9, 0),
        end_time=time(11, 0),
        max_farmers=5,
        max_concurrent_serving=2,
    )
    f1 = _make_farmer(10)
    f2 = _make_farmer(11)
    b1 = create_booking(f1.user, {'slot_id': slot.id})
    b2 = create_booking(f2.user, {'slot_id': slot.id})
    check_in_booking(b1['id'], f1.user)
    check_in_booking(b2['id'], f2.user)

    def attempt_call(staff_user):
        close_old_connections()
        try:
            res = call_next(slot.id, staff_user)
            return ('ok', res['id'])
        except ConflictException as exc:
            return ('conflict', exc.message)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(attempt_call, [staff1, staff2]))

    called_ids = [o[1] for o in outcomes if o[0] == 'ok']
    assert len(called_ids) == 2
    assert len(set(called_ids)) == 2
    assert Booking.objects.filter(slot=slot, status=BookingStatus.CALLED).count() == 2


@pytest.mark.django_db(transaction=True)
def test_concurrent_duplicate_payment_rejected():
    centre = ProcurementCentre.objects.create(
        code='CPY', name='Pay Conc Centre', location='Ludhiana', district='Ludhiana', contact_number='9815000777'
    )
    staff = User.objects.create_user(
        email='cpaystaff@test.in', phone='9000007001', full_name='Pay Staff', password='Password123', role=Roles.STAFF
    )
    sp = StaffProfile.objects.create(user=staff)
    sp.assigned_centres.add(centre)
    farmer = _make_farmer(20)
    CropPrice.objects.create(
        crop_name='Wheat', unit='Quintal', price_per_unit=Decimal('2200.00'), effective_from=date.today() - timedelta(days=10)
    )
    proc = create_procurement(
        {
            'is_walk_in': True,
            'farmer_id': farmer.id,
            'centre_id': centre.id,
            'crop_name': 'Wheat',
            'quantity': '10.00',
            'unit': 'Quintal',
        },
        staff,
    )

    def attempt_pay(idx):
        close_old_connections()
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
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=3) as pool:
        outcomes = list(pool.map(attempt_pay, [1, 2, 3]))

    successes = [o for o in outcomes if o[0] == 'ok']
    conflicts = [o for o in outcomes if o[0] == 'conflict']

    assert len(successes) == 1
    assert len(conflicts) == 2
    assert PaymentEntry.objects.filter(procurement_id=proc['id']).count() == 1

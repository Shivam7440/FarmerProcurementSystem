from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Count, F, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from accounts.models import FarmerProfile, StaffProfile, User
from accounts.services import create_privileged_user, register_farmer
from core.constants import BookingStatus, PaymentMethod, PaymentStatus, Roles
from core.models import AuditLog
from farmers.reports_service import get_system_report
from notifications.models import Notification
from payments.models import PaymentEntry
from payments.services import record_payment_entry
from procurement.models import CropPrice, Procurement, ProcurementCentre, Slot
from procurement.services import create_centre, create_crop_price, create_procurement, create_slot
from queue_management.models import Booking
from queue_management.services import (
    call_next,
    cancel_booking,
    check_in_booking,
    create_booking,
    mark_no_show,
    mark_serving,
)

DEMO_ADMIN_EMAIL = 'admin@procurement.in'

DEMO_CENTRES = [
    {
        'code': 'LDH',
        'name': 'Ludhiana Grain Mandi',
        'location': 'Gill Road, Ludhiana',
        'address': 'Plot 14, New Grain Market, Gill Road, Ludhiana, Punjab 141003',
        'district': 'Ludhiana',
        'contact_number': '9815100101',
        'opening_time': '08:00',
        'closing_time': '18:00',
    },
    {
        'code': 'JLD',
        'name': 'Jalandhar Krishi Kendra',
        'location': 'GT Road, Jalandhar',
        'address': 'Sector 4, Mandi Complex, GT Road, Jalandhar, Punjab 144001',
        'district': 'Jalandhar',
        'contact_number': '9815100102',
        'opening_time': '08:00',
        'closing_time': '18:00',
    },
    {
        'code': 'ASR',
        'name': 'Amritsar Bhagtanwala Mandi',
        'location': 'Tarn Taran Road, Amritsar',
        'address': 'Gate 2, Bhagtanwala Grain Market, Amritsar, Punjab 143001',
        'district': 'Amritsar',
        'contact_number': '9815100103',
        'opening_time': '08:00',
        'closing_time': '18:00',
    },
    {
        'code': 'PTL',
        'name': 'Patiala Anaj Mandi',
        'location': 'Sirhind Road, Patiala',
        'address': 'Block B, New Anaj Mandi, Sirhind Road, Patiala, Punjab 147001',
        'district': 'Patiala',
        'contact_number': '9815100104',
        'opening_time': '08:00',
        'closing_time': '18:00',
    },
]

DEMO_STAFF = [
    ('Harjinder Singh Gill', 'staff.ludhiana@procurement.in', '9000000101', 'LDH'),
    ('Simranjit Kaur Sandhu', 'staff.jalandhar@procurement.in', '9000000102', 'JLD'),
    ('Kulwinder Singh Randhawa', 'staff.amritsar@procurement.in', '9000000103', 'ASR'),
    ('Jaspreet Kaur Sidhu', 'staff.patiala@procurement.in', '9000000104', 'PTL'),
]

DEMO_FARMERS = [
    ('Gurpreet Singh Grewal', 'gurpreet@farmer.in', '9876500101', 'Sahnewal', 'Ludhiana'),
    ('Manpreet Kaur Dhillon', 'manpreet@farmer.in', '9876500102', 'Doraha', 'Ludhiana'),
    ('Balwinder Singh Brar', 'balwinder@farmer.in', '9876500103', 'Jagraon', 'Ludhiana'),
    ('Navjot Kaur Bajwa', 'navjot@farmer.in', '9876500104', 'Raikot', 'Ludhiana'),
    ('Sukhdev Singh Mann', 'sukhdev@farmer.in', '9876500105', 'Khanna', 'Ludhiana'),
    ('Amrik Singh Cheema', 'amrik@farmer.in', '9876500106', 'Phillaur', 'Jalandhar'),
    ('Harpreet Kaur Atwal', 'harpreet@farmer.in', '9876500107', 'Nakodar', 'Jalandhar'),
    ('Rajinder Singh Johal', 'rajinder@farmer.in', '9876500108', 'Kartarpur', 'Jalandhar'),
    ('Karamjit Kaur Purewal', 'karamjit@farmer.in', '9876500109', 'Adampur', 'Jalandhar'),
    ('Daljit Singh Aulakh', 'daljit@farmer.in', '9876500110', 'Ajnala', 'Amritsar'),
    ('Gurdeep Kaur Chahal', 'gurdeep@farmer.in', '9876500111', 'Majitha', 'Amritsar'),
    ('Paramjit Singh Virk', 'paramjit@farmer.in', '9876500112', 'Rayya', 'Amritsar'),
    ('Jaswinder Kaur Bains', 'jaswinder@farmer.in', '9876500113', 'Jandiala Guru', 'Amritsar'),
    ('Satnam Singh Sohi', 'satnam@farmer.in', '9876500114', 'Nabha', 'Patiala'),
    ('Rupinder Kaur Tiwana', 'rupinder@farmer.in', '9876500115', 'Rajpura', 'Patiala'),
    ('charanjit Singh Pannu', 'charanjit@farmer.in', '9876500116', 'Samana', 'Patiala'),
    ('Bhupinder Singh Kahlon', 'bhupinder@farmer.in', '9876500117', 'Patran', 'Patiala'),
    ('Tejinder Kaur Mangat', 'tejinder@farmer.in', '9876500118', 'Payal', 'Ludhiana'),
]

CROPS = [
    ('Wheat', 'Quintal', Decimal('2150.00'), Decimal('2275.00'), Decimal('18.50')),
    ('Paddy', 'Quintal', Decimal('2183.00'), Decimal('2320.00'), Decimal('24.00')),
    ('Mustard', 'Quintal', Decimal('5450.00'), Decimal('5650.00'), Decimal('8.00')),
    ('Maize', 'Quintal', Decimal('2090.00'), Decimal('2225.00'), Decimal('14.00')),
    ('Cotton', 'Quintal', Decimal('6620.00'), Decimal('7121.00'), Decimal('11.50')),
]

PAYMENT_MODES = [
    PaymentMethod.UPI,
    PaymentMethod.BANK_TRANSFER,
    PaymentMethod.CASH,
    PaymentMethod.CHEQUE,
]


class Command(BaseCommand):
    help = 'Seed idempotent realistic Punjab agricultural procurement demo data.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Clear existing demo data before seeding.')
        parser.add_argument('--force', action='store_true', help='Allow running even when DEBUG=False.')

    def handle(self, *args, **options):
        if not settings.DEBUG and not options.get('force'):
            raise CommandError('Refusing to seed demo data when DEBUG=False. Pass --force to override.')

        if options.get('reset'):
            self._reset_demo_data()

        if User.objects.filter(email=DEMO_ADMIN_EMAIL).exists() and Booking.objects.exists():
            self.stdout.write(self.style.WARNING('Demo data already present. Verifying consistency...'))
            self._verify_consistency()
            self._print_summary()
            return

        self.stdout.write('Seeding demo data through application services...')
        self._seed_all()
        self._verify_consistency()
        self._print_summary()

    @transaction.atomic
    def _reset_demo_data(self):
        self.stdout.write('Clearing existing demo data...')
        PaymentEntry.objects.all().delete()
        Procurement.objects.all().delete()
        Booking.objects.all().delete()
        Slot.objects.all().delete()
        CropPrice.objects.all().delete()
        Notification.objects.all().delete()
        AuditLog.objects.all().delete()
        StaffProfile.objects.all().delete()
        FarmerProfile.objects.all().delete()
        ProcurementCentre.objects.all().delete()
        User.objects.filter(is_superuser=False).delete()
        User.objects.filter(email=DEMO_ADMIN_EMAIL).delete()

    def _seed_all(self):
        today = timezone.localdate()

        # 1. Admin
        admin_data = create_privileged_user({
            'full_name': 'Rajeshwar Singh Admin',
            'email': DEMO_ADMIN_EMAIL,
            'phone': '9000000001',
            'password': 'Admin@123',
            'role': Roles.ADMIN,
        })
        admin_user = User.objects.get(pk=admin_data['id'])

        # 2. Centres
        centres_by_code = {}
        for c in DEMO_CENTRES:
            created = create_centre(c, admin_user)
            centres_by_code[created['code']] = ProcurementCentre.objects.get(pk=created['id'])

        # 3. Staff assigned to centres
        staff_by_code = {}
        for full_name, email, phone, code in DEMO_STAFF:
            created = create_privileged_user(
                {
                    'full_name': full_name,
                    'email': email,
                    'phone': phone,
                    'password': 'Staff@123',
                    'role': Roles.STAFF,
                    'centre_ids': [centres_by_code[code].id],
                },
                actor=admin_user,
            )
            staff_by_code[code] = User.objects.get(pk=created['id'])

        # 4. Farmers (spread created_at across last 120 days for growth chart)
        farmer_users = []
        for idx, (full_name, email, phone, village, district) in enumerate(DEMO_FARMERS):
            res = register_farmer({
                'full_name': full_name.title(),
                'email': email,
                'phone': phone,
                'password': 'Farmer@123',
                'village': village,
                'district': district,
                'state': 'Punjab',
                'address': f'House {12 + idx}, {village}, {district}',
            })
            f_user = User.objects.get(pk=res['user']['id'])
            reg_days_ago = max(1, 118 - (idx * 6))
            reg_dt = timezone.now() - timedelta(days=reg_days_ago)
            User.objects.filter(pk=f_user.id).update(created_at=reg_dt)
            farmer_users.append(f_user)

        # 5. Crop Prices (historical + current)
        for crop_name, unit, old_price, curr_price, _ in CROPS:
            create_crop_price(
                {
                    'crop_name': crop_name,
                    'unit': unit,
                    'price_per_unit': old_price,
                    'effective_from': today - timedelta(days=125),
                    'notes': 'Previous season MSP reference price',
                },
                admin_user,
            )
            create_crop_price(
                {
                    'crop_name': crop_name,
                    'unit': unit,
                    'price_per_unit': curr_price,
                    'effective_from': today - timedelta(days=35),
                    'notes': 'Current season MSP reference price',
                },
                admin_user,
            )

        # 6. Historical slots & bookings across last 120 days (52+ completed/cancelled/no_show bookings)
        centre_codes = ['LDH', 'JLD', 'ASR', 'PTL']
        history_offsets = [115, 108, 100, 92, 85, 78, 70, 62, 55, 48, 40, 33, 27, 21, 16, 11, 7, 4, 2]
        booking_counter = 0

        for step_idx, days_ago in enumerate(history_offsets):
            slot_date = today - timedelta(days=days_ago)
            for c_idx, code in enumerate(centre_codes):
                if (step_idx + c_idx) % 2 != 0 and days_ago > 30:
                    continue
                centre = centres_by_code[code]
                staff_user = staff_by_code[code]
                slot_dict = create_slot(
                    {
                        'centre_id': centre.id,
                        'date': slot_date,
                        'start_time': time(9, 0),
                        'end_time': time(12, 0),
                        'max_farmers': 4,
                        'max_concurrent_serving': 1,
                    },
                    staff_user,
                )
                slot_id = slot_dict['id']

                # Book 2-3 farmers in this historical slot
                for f_offset in range(2):
                    farmer_user = farmer_users[(step_idx * 3 + c_idx * 2 + f_offset) % len(farmer_users)]
                    if Booking.objects.filter(
                        farmer__user=farmer_user, booking_date=slot_date, status__in=BookingStatus.ACTIVE
                    ).exists():
                        continue

                    b = create_booking(farmer_user, {'slot_id': slot_id}, allow_past=True)
                    booking_counter += 1
                    b_id = b['id']

                    if booking_counter % 11 == 0:
                        cancel_booking(farmer_user, b_id, {'reason': 'Weather delay'}, bypass_cutoff=True)
                        continue

                    check_in_booking(b_id, farmer_user)
                    call_next(slot_id, staff_user)

                    if booking_counter % 9 == 0:
                        mark_no_show(b_id, staff_user)
                        continue

                    mark_serving(b_id, staff_user)
                    crop_name, unit, _, _, base_qty = CROPS[(booking_counter + c_idx) % len(CROPS)]
                    qty = base_qty + Decimal(str((booking_counter % 5) * 1.5))
                    proc = create_procurement(
                        {
                            'booking_id': b_id,
                            'crop_name': crop_name,
                            'quantity': qty,
                            'unit': unit,
                        },
                        staff_user,
                    )

                    # Set realistic serving/completion timestamps for 30-day average service ETA
                    serve_dt = timezone.make_aware(datetime.combine(slot_date, time(9, 15 + f_offset * 12)))
                    done_dt = serve_dt + timedelta(minutes=8 + (booking_counter % 6))
                    Booking.objects.filter(pk=b_id).update(serving_at=serve_dt, completed_at=done_dt)
                    Procurement.objects.filter(pk=proc['id']).update(procurement_date=slot_date)

                    # Payments: mostly paid, some partial, some pending
                    total_amt = Decimal(proc['total_amount'])
                    mode = PAYMENT_MODES[booking_counter % len(PAYMENT_MODES)]
                    pay_dt = done_dt + timedelta(hours=2)

                    if booking_counter % 7 == 0:
                        # Pending (0 paid)
                        pass
                    elif booking_counter % 5 == 0:
                        # Partial (~50%)
                        part = (total_amt / Decimal('2')).quantize(Decimal('0.01'))
                        record_payment_entry(
                            {
                                'procurement_id': proc['id'],
                                'amount': part,
                                'payment_method': mode,
                                'transaction_id': f'TXN-{code}-{booking_counter:04d}-A',
                                'payment_date': pay_dt,
                                'notes': 'First installment',
                            },
                            staff_user,
                        )
                    else:
                        record_payment_entry(
                            {
                                'procurement_id': proc['id'],
                                'amount': total_amt,
                                'payment_method': mode,
                                'transaction_id': f'TXN-{code}-{booking_counter:04d}',
                                'payment_date': pay_dt,
                                'notes': 'Full settlement',
                            },
                            staff_user,
                        )

        # 7. Today's live queue at Ludhiana (slot with serving + called + waiting + confirmed + completed)
        ldh_staff = staff_by_code['LDH']
        live_slot_dict = create_slot(
            {
                'centre_id': centres_by_code['LDH'].id,
                'date': today,
                'start_time': time(8, 0),
                'end_time': time(23, 55),
                'max_farmers': 10,
                'max_concurrent_serving': 2,
            },
            ldh_staff,
        )
        live_slot_id = live_slot_dict['id']

        # Farmer 0: completed earlier today
        b_done = create_booking(farmer_users[0], {'slot_id': live_slot_id}, allow_past=True)
        check_in_booking(b_done['id'], farmer_users[0])
        call_next(live_slot_id, ldh_staff)
        mark_serving(b_done['id'], ldh_staff)
        proc_today = create_procurement(
            {'booking_id': b_done['id'], 'crop_name': 'Wheat', 'quantity': Decimal('20.00'), 'unit': 'Quintal'},
            ldh_staff,
        )
        record_payment_entry(
            {
                'procurement_id': proc_today['id'],
                'amount': Decimal(proc_today['total_amount']) / Decimal('2'),
                'payment_method': PaymentMethod.UPI,
                'transaction_id': 'TXN-TODAY-0001',
                'notes': 'Advance installment',
            },
            ldh_staff,
        )

        # Farmer 1: currently SERVING
        b_srv = create_booking(farmer_users[1], {'slot_id': live_slot_id}, allow_past=True)
        check_in_booking(b_srv['id'], farmer_users[1])
        call_next(live_slot_id, ldh_staff)
        mark_serving(b_srv['id'], ldh_staff)

        # Farmer 2: currently CALLED
        b_cal = create_booking(farmer_users[2], {'slot_id': live_slot_id}, allow_past=True)
        check_in_booking(b_cal['id'], farmer_users[2])
        call_next(live_slot_id, ldh_staff)

        # Farmers 3, 4, 5: WAITING in queue
        for idx in [3, 4, 5]:
            bw = create_booking(farmer_users[idx], {'slot_id': live_slot_id}, allow_past=True)
            check_in_booking(bw['id'], farmer_users[idx])

        # Farmer 6: CONFIRMED (upcoming check-in)
        create_booking(farmer_users[6], {'slot_id': live_slot_id}, allow_past=True)

        # Today's second live slot at Jalandhar
        jld_staff = staff_by_code['JLD']
        jld_today = create_slot(
            {
                'centre_id': centres_by_code['JLD'].id,
                'date': today,
                'start_time': time(8, 0),
                'end_time': time(23, 55),
                'max_farmers': 8,
                'max_concurrent_serving': 1,
            },
            jld_staff,
        )
        for idx in [7, 8]:
            bw = create_booking(farmer_users[idx], {'slot_id': jld_today['id']}, allow_past=True)
            check_in_booking(bw['id'], farmer_users[idx])
        call_next(jld_today['id'], jld_staff)

        # 8. Future 7 days of slots (open, partially booked, fully booked)
        for day_offset in range(1, 8):
            f_date = today + timedelta(days=day_offset)
            for c_idx, code in enumerate(centre_codes):
                s_staff = staff_by_code[code]
                s_centre = centres_by_code[code]
                morning = create_slot(
                    {
                        'centre_id': s_centre.id,
                        'date': f_date,
                        'start_time': time(9, 0),
                        'end_time': time(12, 0),
                        'max_farmers': 3 if day_offset == 1 and code == 'ASR' else 6,
                    },
                    s_staff,
                )
                afternoon = create_slot(
                    {
                        'centre_id': s_centre.id,
                        'date': f_date,
                        'start_time': time(14, 0),
                        'end_time': time(17, 0),
                        'max_farmers': 6,
                    },
                    s_staff,
                )
                # Fill Amritsar tomorrow morning completely to demonstrate FULL slot
                if day_offset == 1 and code == 'ASR':
                    for f_i in [9, 10, 11]:
                        create_booking(farmer_users[f_i], {'slot_id': morning['id']})
                elif day_offset <= 3:
                    # Partially book morning slot
                    f_user = farmer_users[(day_offset * 4 + c_idx) % len(farmer_users)]
                    if not Booking.objects.filter(
                        farmer__user=f_user,
                        booking_date=f_date,
                        status__in=BookingStatus.ACTIVE,
                    ).exists():
                        create_booking(f_user, {'slot_id': morning['id']})
                # Afternoon stays completely open (`0/6`)
                _ = afternoon

    def _verify_consistency(self):
        duplicate_tokens = (
            Booking.objects.values('slot_id', 'token_number')
            .annotate(cnt=Count('id'))
            .filter(cnt__gt=1)
            .count()
        )
        if duplicate_tokens:
            raise CommandError(f'Consistency check failed: {duplicate_tokens} duplicate tokens found.')

        overbooked = Slot.objects.filter(booked_count__gt=F('max_farmers')).count()
        if overbooked:
            raise CommandError(f'Consistency check failed: {overbooked} overbooked slots found.')

        report = get_system_report()
        db_proc_total = Procurement.objects.aggregate(total=Coalesce(Sum('total_amount'), Decimal('0.00')))['total']
        db_paid_total = PaymentEntry.objects.aggregate(total=Coalesce(Sum('amount'), Decimal('0.00')))['total']

        if Decimal(report['procurement_summary']['total_value']) != db_proc_total:
            raise CommandError('Consistency check failed: report procurement total mismatch.')
        if Decimal(report['payment_summary']['total_paid_amount']) != db_paid_total:
            raise CommandError('Consistency check failed: report paid total mismatch.')

        # Check every procurement paid_amount equals sum of its PaymentEntry rows
        for proc in Procurement.objects.all():
            entry_sum = proc.payment_entries.aggregate(total=Coalesce(Sum('amount'), Decimal('0.00')))['total']
            if proc.paid_amount != entry_sum:
                raise CommandError(f'Consistency check failed for {proc.receipt_number}: {proc.paid_amount} != {entry_sum}')

        self.stdout.write(self.style.SUCCESS('Consistency check PASSED (0 duplicates, 0 overbooked, aggregates match).'))

    def _print_summary(self):
        self.stdout.write('\n=== Demo Seed Summary ===')
        self.stdout.write(f'  Users:        {User.objects.count()} (Farmers: {FarmerProfile.objects.count()}, Staff: {StaffProfile.objects.count()})')
        self.stdout.write(f'  Centres:      {ProcurementCentre.objects.count()}')
        self.stdout.write(f'  Slots:        {Slot.objects.count()}')
        self.stdout.write(f'  Bookings:     {Booking.objects.count()}')
        for status_val, _ in BookingStatus.CHOICES:
            self.stdout.write(f'    - {status_val:<10}: {Booking.objects.filter(status=status_val).count()}')
        self.stdout.write(f'  Crop Prices:  {CropPrice.objects.count()}')
        self.stdout.write(f'  Procurements: {Procurement.objects.count()}')
        self.stdout.write(f'  Payments:     {PaymentEntry.objects.count()} (Pending: {Procurement.objects.filter(payment_status=PaymentStatus.PENDING).count()}, Partial: {Procurement.objects.filter(payment_status=PaymentStatus.PARTIAL).count()}, Paid: {Procurement.objects.filter(payment_status=PaymentStatus.PAID).count()})')
        self.stdout.write(f'  Notifications:{Notification.objects.count()}')
        self.stdout.write(f'  Audit Logs:   {AuditLog.objects.count()}')
        self.stdout.write('\n=== Demo Credentials ===')
        self.stdout.write('  Admin : admin@procurement.in / Admin@123')
        self.stdout.write('  Staff : staff.ludhiana@procurement.in / Staff@123 (also jalandhar, amritsar, patiala)')
        self.stdout.write('  Farmer: gurpreet@farmer.in / Farmer@123 (18 farmers seeded)')

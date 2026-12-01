from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts.services import create_privileged_user, register_farmer
from accounts.user import load_user_by_id
from core.constants import BookingStatus, PaymentMethod, PaymentStatus, Roles
from core.indexes import ensure_indexes
from core.mongo import Collections, col, parse_oid, to_decimal
from farmers.reports_service import get_system_report
from payments.services import record_payment_entry
from procurement.services import create_centre, create_crop_price, create_procurement, create_slot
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
    ('Charanjit Singh Pannu', 'charanjit@farmer.in', '9876500116', 'Samana', 'Patiala'),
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
    help = 'Seed idempotent realistic Punjab agricultural procurement demo data in MongoDB.'

    def add_arguments(self, parser):
        parser.add_argument('--reset', action='store_true', help='Clear existing demo data before seeding.')
        parser.add_argument('--force', action='store_true', help='Allow running even when DEBUG=False.')

    def handle(self, *args, **options):
        if not settings.DEBUG and not options.get('force'):
            raise CommandError('Refusing to seed demo data when DEBUG=False. Pass --force to override.')

        ensure_indexes()

        if options.get('reset'):
            self._reset_demo_data()

        if col(Collections.USERS).find_one({'email': DEMO_ADMIN_EMAIL}, {'_id': 1}) and col(Collections.BOOKINGS).count_documents({}) > 0:
            self.stdout.write(self.style.WARNING('Demo data already present. Verifying consistency...'))
            self._verify_consistency()
            self._print_summary()
            return

        self.stdout.write('Seeding MongoDB demo data through application services...')
        self._seed_all()
        self._verify_consistency()
        self._print_summary()

    def _reset_demo_data(self):
        self.stdout.write('Clearing existing MongoDB collections...')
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

    def _seed_all(self):
        today = timezone.localdate()

        admin_data = create_privileged_user({
            'full_name': 'Rajeshwar Singh Admin',
            'email': DEMO_ADMIN_EMAIL,
            'phone': '9000000001',
            'password': 'Admin@123',
            'role': Roles.ADMIN,
        })
        admin_user = load_user_by_id(admin_data['id'])

        centres_by_code = {}
        for c in DEMO_CENTRES:
            created = create_centre(c, admin_user)
            centres_by_code[created['code']] = created

        staff_by_code = {}
        for full_name, email, phone, code in DEMO_STAFF:
            created = create_privileged_user(
                {
                    'full_name': full_name,
                    'email': email,
                    'phone': phone,
                    'password': 'Staff@123',
                    'role': Roles.STAFF,
                    'centre_ids': [centres_by_code[code]['id']],
                },
                actor=admin_user,
            )
            staff_by_code[code] = load_user_by_id(created['id'])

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
            f_user = load_user_by_id(res['user']['id'])
            reg_days_ago = max(1, 118 - (idx * 6))
            reg_dt = timezone.now() - timedelta(days=reg_days_ago)
            col(Collections.USERS).update_one({'_id': f_user._id}, {'$set': {'created_at': reg_dt}})
            farmer_users.append(f_user)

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

        centre_codes = ['LDH', 'JLD', 'ASR', 'PTL']
        history_offsets = [115, 108, 100, 92, 85, 78, 70, 62, 55, 48, 40, 33, 27, 21, 16, 11, 7, 4, 2]
        booking_counter = 0

        for step_idx, days_ago in enumerate(history_offsets):
            slot_date = today - timedelta(days=days_ago)
            slot_date_str = slot_date.isoformat()
            for c_idx, code in enumerate(centre_codes):
                if (step_idx + c_idx) % 2 != 0 and days_ago > 30:
                    continue
                centre = centres_by_code[code]
                staff_user = staff_by_code[code]
                slot_dict = create_slot(
                    {
                        'centre_id': centre['id'],
                        'date': slot_date,
                        'start_time': time(9, 0),
                        'end_time': time(12, 0),
                        'max_farmers': 4,
                        'max_concurrent_serving': 1,
                    },
                    staff_user,
                )
                slot_id = slot_dict['id']

                for f_offset in range(2):
                    farmer_user = farmer_users[(step_idx * 3 + c_idx * 2 + f_offset) % len(farmer_users)]
                    fp_oid = parse_oid(farmer_user.farmer_profile['id'])
                    if col(Collections.BOOKINGS).find_one(
                        {'farmer_id': fp_oid, 'booking_date': slot_date_str, 'status': {'$in': list(BookingStatus.ACTIVE)}},
                        {'_id': 1},
                    ):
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

                    serve_dt = timezone.make_aware(datetime.combine(slot_date, time(9, 15 + f_offset * 12)))
                    done_dt = serve_dt + timedelta(minutes=8 + (booking_counter % 6))
                    col(Collections.BOOKINGS).update_one(
                        {'_id': parse_oid(b_id)},
                        {'$set': {'serving_at': serve_dt, 'completed_at': done_dt}},
                    )
                    col(Collections.PROCUREMENTS).update_one(
                        {'_id': parse_oid(proc['id'])},
                        {'$set': {'procurement_date': slot_date_str}},
                    )

                    total_amt = Decimal(proc['total_amount'])
                    mode = PAYMENT_MODES[booking_counter % len(PAYMENT_MODES)]
                    pay_dt = done_dt + timedelta(hours=2)

                    if booking_counter % 7 == 0:
                        pass
                    elif booking_counter % 5 == 0:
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

        ldh_staff = staff_by_code['LDH']
        live_slot_dict = create_slot(
            {
                'centre_id': centres_by_code['LDH']['id'],
                'date': today,
                'start_time': time(8, 0),
                'end_time': time(23, 55),
                'max_farmers': 10,
                'max_concurrent_serving': 2,
            },
            ldh_staff,
        )
        live_slot_id = live_slot_dict['id']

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

        b_srv = create_booking(farmer_users[1], {'slot_id': live_slot_id}, allow_past=True)
        check_in_booking(b_srv['id'], farmer_users[1])
        call_next(live_slot_id, ldh_staff)
        mark_serving(b_srv['id'], ldh_staff)

        b_cal = create_booking(farmer_users[2], {'slot_id': live_slot_id}, allow_past=True)
        check_in_booking(b_cal['id'], farmer_users[2])
        call_next(live_slot_id, ldh_staff)

        for idx in [3, 4, 5]:
            bw = create_booking(farmer_users[idx], {'slot_id': live_slot_id}, allow_past=True)
            check_in_booking(bw['id'], farmer_users[idx])

        create_booking(farmer_users[6], {'slot_id': live_slot_id}, allow_past=True)

        jld_staff = staff_by_code['JLD']
        jld_today = create_slot(
            {
                'centre_id': centres_by_code['JLD']['id'],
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

        for day_offset in range(1, 8):
            f_date = today + timedelta(days=day_offset)
            f_date_str = f_date.isoformat()
            for c_idx, code in enumerate(centre_codes):
                s_staff = staff_by_code[code]
                s_centre = centres_by_code[code]
                morning = create_slot(
                    {
                        'centre_id': s_centre['id'],
                        'date': f_date,
                        'start_time': time(9, 0),
                        'end_time': time(12, 0),
                        'max_farmers': 3 if day_offset == 1 and code == 'ASR' else 6,
                    },
                    s_staff,
                )
                create_slot(
                    {
                        'centre_id': s_centre['id'],
                        'date': f_date,
                        'start_time': time(14, 0),
                        'end_time': time(17, 0),
                        'max_farmers': 6,
                    },
                    s_staff,
                )
                if day_offset == 1 and code == 'ASR':
                    for f_i in [9, 10, 11]:
                        create_booking(farmer_users[f_i], {'slot_id': morning['id']})
                elif day_offset <= 3:
                    f_user = farmer_users[(day_offset * 4 + c_idx) % len(farmer_users)]
                    fp_oid = parse_oid(f_user.farmer_profile['id'])
                    if not col(Collections.BOOKINGS).find_one(
                        {'farmer_id': fp_oid, 'booking_date': f_date_str, 'status': {'$in': list(BookingStatus.ACTIVE)}},
                        {'_id': 1},
                    ):
                        create_booking(f_user, {'slot_id': morning['id']})

    def _verify_consistency(self):
        duplicate_tokens = list(
            col(Collections.BOOKINGS).aggregate([
                {'$group': {'_id': {'slot_id': '$slot_id', 'token_number': '$token_number'}, 'cnt': {'$sum': 1}}},
                {'$match': {'cnt': {'$gt': 1}}},
            ])
        )
        if duplicate_tokens:
            raise CommandError(f'Consistency check failed: {len(duplicate_tokens)} duplicate tokens found.')

        overbooked = col(Collections.SLOTS).count_documents({'$expr': {'$gt': ['$booked_count', '$max_farmers']}})
        if overbooked:
            raise CommandError(f'Consistency check failed: {overbooked} overbooked slots found.')

        report = get_system_report()
        proc_sum = list(col(Collections.PROCUREMENTS).aggregate([{'$group': {'_id': None, 'total': {'$sum': '$total_amount'}}}]))
        pay_sum = list(col(Collections.PAYMENTS).aggregate([{'$group': {'_id': None, 'total': {'$sum': '$amount'}}}]))
        db_proc_total = to_decimal(proc_sum[0]['total']).quantize(Decimal('0.01')) if proc_sum else Decimal('0.00')
        db_paid_total = to_decimal(pay_sum[0]['total']).quantize(Decimal('0.01')) if pay_sum else Decimal('0.00')

        if Decimal(report['procurement_summary']['total_value']) != db_proc_total:
            raise CommandError('Consistency check failed: report procurement total mismatch.')
        if Decimal(report['payment_summary']['total_paid_amount']) != db_paid_total:
            raise CommandError('Consistency check failed: report paid total mismatch.')

        pay_by_proc = {
            row['_id']: to_decimal(row['total']).quantize(Decimal('0.01'))
            for row in col(Collections.PAYMENTS).aggregate([
                {'$group': {'_id': '$procurement_id', 'total': {'$sum': '$amount'}}}
            ])
        }
        for proc in col(Collections.PROCUREMENTS).find({}):
            paid_stored = to_decimal(proc.get('paid_amount', '0.00')).quantize(Decimal('0.01'))
            paid_entries = pay_by_proc.get(proc['_id'], Decimal('0.00'))
            if paid_stored != paid_entries:
                raise CommandError(
                    f"Consistency check failed for {proc['receipt_number']}: {paid_stored} != {paid_entries}"
                )

        self.stdout.write(self.style.SUCCESS('Consistency check PASSED (0 duplicates, 0 overbooked, aggregates match).'))

    def _print_summary(self):
        self.stdout.write('\n=== MongoDB Demo Seed Summary ===')
        self.stdout.write(
            f'  Users:        {col(Collections.USERS).count_documents({})} '
            f'(Farmers: {col(Collections.FARMERS).count_documents({})}, Staff: {col(Collections.STAFF).count_documents({})})'
        )
        self.stdout.write(f'  Centres:      {col(Collections.CENTRES).count_documents({})}')
        self.stdout.write(f'  Slots:        {col(Collections.SLOTS).count_documents({})}')
        self.stdout.write(f'  Bookings:     {col(Collections.BOOKINGS).count_documents({})}')
        for status_val, _ in BookingStatus.CHOICES:
            self.stdout.write(f"    - {status_val:<10}: {col(Collections.BOOKINGS).count_documents({'status': status_val})}")
        self.stdout.write(f'  Crop Prices:  {col(Collections.CROP_PRICES).count_documents({})}')
        self.stdout.write(f'  Procurements: {col(Collections.PROCUREMENTS).count_documents({})}')
        self.stdout.write(
            f'  Payments:     {col(Collections.PAYMENTS).count_documents({})} '
            f"(Pending: {col(Collections.PROCUREMENTS).count_documents({'payment_status': PaymentStatus.PENDING})}, "
            f"Partial: {col(Collections.PROCUREMENTS).count_documents({'payment_status': PaymentStatus.PARTIAL})}, "
            f"Paid: {col(Collections.PROCUREMENTS).count_documents({'payment_status': PaymentStatus.PAID})})"
        )
        self.stdout.write(f'  Notifications:{col(Collections.NOTIFICATIONS).count_documents({})}')
        self.stdout.write(f'  Audit Logs:   {col(Collections.AUDIT_LOGS).count_documents({})}')
        self.stdout.write('\n=== Demo Credentials ===')
        self.stdout.write('  Admin : admin@procurement.in / Admin@123')
        self.stdout.write('  Staff : staff.ludhiana@procurement.in / Staff@123 (also jalandhar, amritsar, patiala)')
        self.stdout.write('  Farmer: gurpreet@farmer.in / Farmer@123 (18 farmers seeded)')

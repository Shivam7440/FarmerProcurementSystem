from decimal import Decimal

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from accounts.models import FarmerProfile
from accounts.permissions import get_assigned_centre_ids
from core.constants import BookingStatus, PaymentStatus, Roles
from core.exceptions import NotFoundException
from payments.models import PaymentEntry
from payments.serializers import PaymentEntrySerializer
from procurement.models import Procurement, ProcurementCentre, Slot
from procurement.serializers import ProcurementSerializer
from queue_management.models import Booking
from queue_management.serializers import BookingSerializer


def get_staff_dashboard(user):
    today = timezone.localdate()
    assigned = get_assigned_centre_ids(user)

    bookings_qs = Booking.objects.filter(booking_date=today)
    slots_qs = Slot.objects.select_related('centre').filter(date=today, is_active=True)
    proc_qs = Procurement.objects.filter(procurement_date=today)
    all_proc_qs = Procurement.objects.all()
    pay_qs = PaymentEntry.objects.filter(payment_date__date=today)
    centres_qs = ProcurementCentre.objects.filter(is_active=True)

    if assigned is not None:
        bookings_qs = bookings_qs.filter(centre_id__in=assigned)
        slots_qs = slots_qs.filter(centre_id__in=assigned)
        proc_qs = proc_qs.filter(centre_id__in=assigned)
        all_proc_qs = all_proc_qs.filter(centre_id__in=assigned)
        pay_qs = pay_qs.filter(centre_id__in=assigned)
        centres_qs = centres_qs.filter(id__in=assigned)

    booking_counts = bookings_qs.aggregate(
        total=Count('id'),
        confirmed=Count('id', filter=Q(status=BookingStatus.CONFIRMED)),
        waiting=Count('id', filter=Q(status=BookingStatus.WAITING)),
        called=Count('id', filter=Q(status=BookingStatus.CALLED)),
        serving=Count('id', filter=Q(status=BookingStatus.SERVING)),
        completed=Count('id', filter=Q(status=BookingStatus.COMPLETED)),
        cancelled=Count('id', filter=Q(status=BookingStatus.CANCELLED)),
        no_show=Count('id', filter=Q(status=BookingStatus.NO_SHOW)),
    )

    slots_annotated = slots_qs.annotate(
        waiting_count=Count('bookings', filter=Q(bookings__status=BookingStatus.WAITING)),
        in_service_count=Count('bookings', filter=Q(bookings__status__in=BookingStatus.IN_SERVICE)),
    ).order_by('start_time', 'id')

    active_slots = [
        {
            'slot_id': s.id,
            'centre_id': s.centre_id,
            'centre_code': s.centre.code,
            'centre_name': s.centre.name,
            'start_time': s.start_time.strftime('%H:%M:%S'),
            'end_time': s.end_time.strftime('%H:%M:%S'),
            'current_token': s.current_token,
            'waiting_count': s.waiting_count,
            'in_service_count': s.in_service_count,
            'booked_count': s.booked_count,
            'max_farmers': s.max_farmers,
        }
        for s in slots_annotated
    ]

    proc_agg = proc_qs.aggregate(
        total_records=Count('id'),
        total_quantity=Coalesce(Sum('quantity'), Decimal('0.00')),
        total_value=Coalesce(Sum('total_amount'), Decimal('0.00')),
    )
    pending_proc = all_proc_qs.exclude(payment_status=PaymentStatus.PAID).aggregate(
        pending_count=Count('id'),
        pending_amount=Coalesce(Sum(F('total_amount') - F('paid_amount')), Decimal('0.00')),
    )
    pay_agg = pay_qs.aggregate(
        paid_count=Count('id'),
        paid_total=Coalesce(Sum('amount'), Decimal('0.00')),
    )

    return {
        'booking_stats': booking_counts,
        'active_slots': active_slots,
        'procurement_stats': {
            'total_records': proc_agg['total_records'],
            'total_quantity': str(proc_agg['total_quantity']),
            'total_value': str(proc_agg['total_value']),
        },
        'payment_stats': {
            'paid_count': pay_agg['paid_count'],
            'paid_total': str(pay_agg['paid_total']),
            'pending_count': pending_proc['pending_count'],
            'pending_amount': str(pending_proc['pending_amount']),
        },
        'active_centre_count': centres_qs.count(),
        'generated_at': timezone.now().isoformat(),
    }


def list_farmers_queryset(keyword=None, district=None, village=None, ordering='user__full_name'):
    queryset = FarmerProfile.objects.select_related('user').annotate(
        booking_count=Count('bookings', distinct=True),
        completed_count=Count('bookings', filter=Q(bookings__status=BookingStatus.COMPLETED), distinct=True),
    )
    if keyword:
        queryset = queryset.filter(
            Q(user__full_name__icontains=keyword)
            | Q(user__phone__icontains=keyword)
            | Q(user__email__icontains=keyword)
            | Q(village__icontains=keyword)
        )
    if district:
        queryset = queryset.filter(district__iexact=district)
    if village:
        queryset = queryset.filter(village__iexact=village)

    allowed_orderings = {'user__full_name', '-user__full_name', 'district', 'village', '-created_at'}
    if ordering in allowed_orderings:
        queryset = queryset.order_by(ordering, 'id')
    return queryset


def get_farmer_detail(farmer_id, requesting_user):
    farmer = FarmerProfile.objects.select_related('user').filter(pk=farmer_id).first()
    if not farmer:
        raise NotFoundException('Farmer profile not found.')

    assigned = get_assigned_centre_ids(requesting_user) if requesting_user.role == Roles.STAFF else None

    bookings_qs = Booking.objects.select_related('farmer__user', 'centre', 'slot', 'procurement').filter(farmer=farmer)
    proc_qs = Procurement.objects.select_related('farmer__user', 'centre', 'booking', 'recorded_by').filter(farmer=farmer)
    pay_qs = PaymentEntry.objects.select_related('procurement', 'farmer__user', 'centre', 'recorded_by').filter(farmer=farmer)

    if assigned is not None:
        bookings_qs = bookings_qs.filter(centre_id__in=assigned)
        proc_qs = proc_qs.filter(centre_id__in=assigned)
        pay_qs = pay_qs.filter(centre_id__in=assigned)

    return {
        'farmer': {
            'id': farmer.id,
            'user_id': farmer.user_id,
            'full_name': farmer.user.full_name,
            'email': farmer.user.email,
            'phone': farmer.user.phone,
            'address': farmer.address,
            'village': farmer.village,
            'district': farmer.district,
            'state': farmer.state,
            'is_active': farmer.user.is_active,
        },
        'bookings': BookingSerializer(bookings_qs.order_by('-created_at')[:25], many=True).data,
        'procurements': ProcurementSerializer(proc_qs.order_by('-procurement_date')[:25], many=True).data,
        'payments': PaymentEntrySerializer(pay_qs.order_by('-payment_date')[:25], many=True).data,
    }

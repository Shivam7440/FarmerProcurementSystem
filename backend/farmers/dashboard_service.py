from decimal import Decimal

from django.db.models import F, Sum
from django.db.models.functions import Coalesce

from accounts.models import FarmerProfile
from core.constants import BookingStatus, PaymentStatus
from core.exceptions import NotFoundException
from notifications.models import Notification
from procurement.models import Procurement
from procurement.serializers import ProcurementSerializer
from queue_management.models import Booking
from queue_management.serializers import BookingSerializer
from queue_management.services import get_average_service_minutes


def _queue_info_for_booking(booking):
    avg_minutes = get_average_service_minutes(booking.centre_id)
    if booking.status in BookingStatus.IN_SERVICE:
        people_ahead = 0
        estimated_wait = 0
    elif booking.status == BookingStatus.WAITING:
        people_ahead = Booking.objects.filter(
            slot_id=booking.slot_id,
            status=BookingStatus.WAITING,
            token_sequence__lt=booking.token_sequence,
        ).count()
        estimated_wait = people_ahead * avg_minutes
    else:
        people_ahead = Booking.objects.filter(
            slot_id=booking.slot_id,
            status__in=[BookingStatus.CONFIRMED, BookingStatus.WAITING],
            token_sequence__lt=booking.token_sequence,
        ).count()
        estimated_wait = people_ahead * avg_minutes

    return {
        'your_token': booking.token_number,
        'current_token': booking.slot.current_token,
        'people_ahead': people_ahead,
        'estimated_wait_minutes': estimated_wait,
        'average_service_minutes': avg_minutes,
    }


def get_dashboard(user):
    farmer = FarmerProfile.objects.select_related('user').filter(user=user).first()
    if not farmer:
        raise NotFoundException('Farmer profile not found.')

    active_booking = (
        Booking.objects.select_related('farmer__user', 'centre', 'slot', 'procurement')
        .filter(farmer=farmer, status__in=BookingStatus.ACTIVE)
        .order_by('booking_date', 'slot__start_time', 'id')
        .first()
    )

    latest_booking = active_booking or (
        Booking.objects.select_related('farmer__user', 'centre', 'slot', 'procurement')
        .filter(farmer=farmer)
        .exclude(status=BookingStatus.CANCELLED)
        .order_by('-booking_date', '-created_at')
        .first()
    )

    queue_info = _queue_info_for_booking(active_booking) if active_booking else None
    latest_proc = (
        Procurement.objects.select_related('farmer__user', 'centre', 'booking', 'recorded_by')
        .filter(farmer=farmer)
        .order_by('-procurement_date', '-created_at')
        .first()
    )

    total_bookings = Booking.objects.filter(farmer=farmer).count()
    completed_bookings = Booking.objects.filter(farmer=farmer, status=BookingStatus.COMPLETED).count()

    proc_agg = Procurement.objects.filter(farmer=farmer).aggregate(
        total_quantity=Coalesce(Sum('quantity'), Decimal('0.00')),
        total_earnings=Coalesce(Sum('paid_amount'), Decimal('0.00')),
    )
    pending_amount = (
        Procurement.objects.filter(farmer=farmer)
        .exclude(payment_status=PaymentStatus.PAID)
        .aggregate(pending=Coalesce(Sum(F('total_amount') - F('paid_amount')), Decimal('0.00')))['pending']
    )

    unread_notifications = Notification.objects.filter(user=user, is_read=False).count()

    return {
        'farmer': {
            'id': farmer.id,
            'full_name': user.full_name,
            'village': farmer.village,
            'district': farmer.district,
            'state': farmer.state,
        },
        'has_active_booking': active_booking is not None,
        'active_booking': BookingSerializer(active_booking).data if active_booking else None,
        'latest_booking': BookingSerializer(latest_booking).data if latest_booking else None,
        'queue': queue_info,
        'latest_procurement': ProcurementSerializer(latest_proc).data if latest_proc else None,
        'statistics': {
            'total_bookings': total_bookings,
            'completed_bookings': completed_bookings,
            'total_quantity': str(proc_agg['total_quantity']),
            'total_earnings': str(proc_agg['total_earnings']),
            'pending_payments': str(pending_amount),
            'unread_notifications': unread_notifications,
        },
    }

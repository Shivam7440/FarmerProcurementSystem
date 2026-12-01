from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Avg, DurationField, ExpressionWrapper, F, Q
from django.utils import timezone

from accounts.models import FarmerProfile
from accounts.permissions import ensure_centre_access
from core.audit import log_audit
from core.constants import BookingStatus, NotificationType, Roles
from core.exceptions import (
    ConflictException,
    NotFoundException,
    PermissionDeniedException,
)
from notifications.services import notify
from procurement.models import Slot
from queue_management.broadcast import broadcast_booking_called, broadcast_queue_update
from queue_management.models import Booking
from queue_management.serializers import (
    BookingCancelSerializer,
    BookingCreateSerializer,
    BookingSerializer,
)


def _slot_start_datetime(slot):
    naive = datetime.combine(slot.date, slot.start_time)
    return timezone.make_aware(naive, timezone.get_current_timezone())


def _slot_end_datetime(slot):
    naive = datetime.combine(slot.date, slot.end_time)
    return timezone.make_aware(naive, timezone.get_current_timezone())


def get_average_service_minutes(centre_id):
    cutoff = timezone.now() - timedelta(days=30)
    avg_duration = (
        Booking.objects.filter(
            centre_id=centre_id,
            status=BookingStatus.COMPLETED,
            serving_at__isnull=False,
            completed_at__isnull=False,
            completed_at__gte=cutoff,
            completed_at__gt=F('serving_at'),
        )
        .annotate(duration=ExpressionWrapper(F('completed_at') - F('serving_at'), output_field=DurationField()))
        .aggregate(avg=Avg('duration'))['avg']
    )
    if avg_duration is None:
        return int(settings.DEFAULT_AVG_SERVICE_MINUTES)
    minutes = round(avg_duration.total_seconds() / 60)
    return max(1, minutes)


def _validate_transition(booking, target_status):
    allowed = BookingStatus.ALLOWED_TRANSITIONS.get(booking.status, set())
    if target_status not in allowed:
        raise ConflictException(
            f"Cannot transition booking from '{booking.status}' to '{target_status}'."
        )


def _schedule_queue_broadcast(slot_id):
    transaction.on_commit(lambda sid=slot_id: broadcast_queue_update(sid, get_queue_status(sid)))


@transaction.atomic
def create_booking(farmer_user, data, allow_past=False):
    serializer = BookingCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    slot_id = serializer.validated_data['slot_id']

    farmer = FarmerProfile.objects.select_for_update().select_related('user').filter(user=farmer_user).first()
    if not farmer:
        raise NotFoundException('Farmer profile not found.')

    slot = Slot.objects.select_for_update().select_related('centre').filter(pk=slot_id).first()
    if not slot:
        raise NotFoundException('The selected procurement slot does not exist.')
    if not slot.is_active:
        raise ConflictException('This procurement slot is no longer active.')
    if not slot.centre.is_active:
        raise ConflictException('This procurement centre is not currently active.')

    now = timezone.localtime()
    if not allow_past and _slot_end_datetime(slot) <= now:
        raise ConflictException('Past procurement slots cannot be booked.')

    if Booking.objects.filter(farmer=farmer, slot=slot, status__in=BookingStatus.ACTIVE).exists():
        raise ConflictException('You already have an active booking for this slot.')

    overlapping = Booking.objects.filter(
        farmer=farmer,
        booking_date=slot.date,
        status__in=BookingStatus.ACTIVE,
        slot__start_time__lt=slot.end_time,
        slot__end_time__gt=slot.start_time,
    ).exists()
    if overlapping:
        raise ConflictException('You already have an overlapping active booking during this time.')

    if slot.booked_count >= slot.max_farmers:
        raise ConflictException('This slot is already full.')

    slot.booked_count += 1
    slot.next_token_seq += 1
    token_sequence = slot.next_token_seq
    token_number = f'{slot.centre.code}-{slot.date:%m%d}-{token_sequence:03d}'
    slot.save(update_fields=['booked_count', 'next_token_seq', 'updated_at'])

    booking = Booking.objects.create(
        farmer=farmer,
        centre=slot.centre,
        slot=slot,
        booking_date=slot.date,
        token_sequence=token_sequence,
        token_number=token_number,
        status=BookingStatus.CONFIRMED,
    )

    notify(
        user_id=farmer.user_id,
        notification_type=NotificationType.BOOKING_CONFIRMED,
        title='Slot Booked',
        message=f'Your slot at {slot.centre.name} is confirmed. Token: {token_number}.',
        metadata={'booking_id': booking.id, 'slot_id': slot.id, 'token_number': token_number},
    )
    log_audit(
        actor=farmer_user,
        action='booking_created',
        resource_type='booking',
        resource_id=booking.id,
        details={'slot_id': slot.id, 'token_number': token_number},
    )
    _schedule_queue_broadcast(slot.id)

    return BookingSerializer(
        Booking.objects.select_related('farmer__user', 'centre', 'slot', 'procurement').get(pk=booking.pk)
    ).data


def list_my_bookings_queryset(farmer_user, status_list=None, q=None, ordering='-created_at'):
    queryset = Booking.objects.select_related('farmer__user', 'centre', 'slot', 'procurement').filter(
        farmer__user=farmer_user
    )
    if status_list:
        queryset = queryset.filter(status__in=status_list)
    if q:
        queryset = queryset.filter(
            Q(token_number__icontains=q) | Q(centre__name__icontains=q)
        )
    allowed_orderings = {'created_at', '-created_at', 'booking_date', '-booking_date', 'token_sequence'}
    if ordering in allowed_orderings:
        queryset = queryset.order_by(ordering, '-id')
    return queryset


def get_booking(user, booking_id):
    booking = (
        Booking.objects.select_related('farmer__user', 'centre', 'slot', 'procurement')
        .filter(pk=booking_id)
        .first()
    )
    if not booking:
        raise NotFoundException('Booking not found.')
    if user.role == Roles.FARMER and booking.farmer.user_id != user.id:
        raise PermissionDeniedException('You do not have permission to view this booking.')
    if user.role == Roles.STAFF:
        ensure_centre_access(user, booking.centre_id)
    return BookingSerializer(booking).data


@transaction.atomic
def check_in_booking(booking_id, actor):
    booking = (
        Booking.objects.select_for_update()
        .select_related('farmer__user', 'centre', 'slot')
        .filter(pk=booking_id)
        .first()
    )
    if not booking:
        raise NotFoundException('Booking not found.')

    if actor.role == Roles.FARMER:
        if booking.farmer.user_id != actor.id:
            raise PermissionDeniedException('You can only check in your own booking.')
    elif actor.role == Roles.STAFF:
        ensure_centre_access(actor, booking.centre_id)

    _validate_transition(booking, BookingStatus.WAITING)

    booking.status = BookingStatus.WAITING
    booking.checked_in_at = timezone.now()
    booking.save(update_fields=['status', 'checked_in_at', 'updated_at'])

    notify(
        user_id=booking.farmer.user_id,
        notification_type=NotificationType.BOOKING_CHECKED_IN,
        title='Checked In to Queue',
        message=f'You are now in the waiting queue with token {booking.token_number}.',
        metadata={'booking_id': booking.id, 'slot_id': booking.slot_id, 'token_number': booking.token_number},
    )
    log_audit(
        actor=actor,
        action='booking_checked_in',
        resource_type='booking',
        resource_id=booking.id,
        details={'token_number': booking.token_number},
    )
    _schedule_queue_broadcast(booking.slot_id)
    return BookingSerializer(booking).data


@transaction.atomic
def open_checkin_window_for_slot(slot_id, actor=None):
    slot = Slot.objects.select_for_update().filter(pk=slot_id).first()
    if not slot:
        raise NotFoundException('Slot not found.')
    if actor and actor.role == Roles.STAFF:
        ensure_centre_access(actor, slot.centre_id)

    bookings = list(
        Booking.objects.select_for_update()
        .select_related('farmer__user')
        .filter(slot=slot, status=BookingStatus.CONFIRMED)
        .order_by('token_sequence')
    )
    now = timezone.now()
    for booking in bookings:
        booking.status = BookingStatus.WAITING
        booking.checked_in_at = now
        booking.save(update_fields=['status', 'checked_in_at', 'updated_at'])
        log_audit(
            actor=actor,
            action='booking_checked_in',
            resource_type='booking',
            resource_id=booking.id,
            details={'token_number': booking.token_number, 'auto_window': True},
        )
    if bookings:
        _schedule_queue_broadcast(slot.id)
    return {'checked_in_count': len(bookings)}


@transaction.atomic
def cancel_booking(actor, booking_id, data=None, bypass_cutoff=False):
    serializer = BookingCancelSerializer(data=data or {})
    serializer.is_valid(raise_exception=True)
    reason = serializer.validated_data.get('reason', '').strip()

    booking = (
        Booking.objects.select_for_update()
        .select_related('farmer__user', 'centre', 'slot')
        .filter(pk=booking_id)
        .first()
    )
    if not booking:
        raise NotFoundException('Booking not found.')

    if actor.role == Roles.FARMER:
        if booking.farmer.user_id != actor.id:
            raise PermissionDeniedException('You can only cancel your own booking.')
        cutoff = _slot_start_datetime(booking.slot) - timedelta(hours=settings.BOOKING_CANCEL_CUTOFF_HOURS)
        if not bypass_cutoff and timezone.localtime() > cutoff:
            raise ConflictException(
                f'Bookings cannot be cancelled within {settings.BOOKING_CANCEL_CUTOFF_HOURS} hours of slot start.'
            )
    elif actor.role == Roles.STAFF:
        ensure_centre_access(actor, booking.centre_id)

    _validate_transition(booking, BookingStatus.CANCELLED)

    slot = Slot.objects.select_for_update().get(pk=booking.slot_id)
    if slot.booked_count > 0:
        slot.booked_count -= 1
        slot.save(update_fields=['booked_count', 'updated_at'])

    booking.status = BookingStatus.CANCELLED
    booking.cancelled_at = timezone.now()
    booking.cancellation_reason = reason or f'Cancelled by {actor.role.lower()}'
    booking.save(update_fields=['status', 'cancelled_at', 'cancellation_reason', 'updated_at'])

    notify(
        user_id=booking.farmer.user_id,
        notification_type=NotificationType.BOOKING_CANCELLED,
        title='Booking Cancelled',
        message=f'Your booking ({booking.token_number}) has been cancelled.',
        metadata={'booking_id': booking.id, 'token_number': booking.token_number},
    )
    log_audit(
        actor=actor,
        action='booking_cancelled',
        resource_type='booking',
        resource_id=booking.id,
        details={'reason': booking.cancellation_reason, 'token_number': booking.token_number},
    )
    _schedule_queue_broadcast(slot.id)
    return BookingSerializer(booking).data


def _brief_booking(booking, avg_service_minutes, waiting_index=None):
    return {
        'booking_id': booking.id,
        'token_number': booking.token_number,
        'token_sequence': booking.token_sequence,
        'farmer_id': booking.farmer_id,
        'farmer_name': booking.farmer.user.full_name,
        'farmer_phone': booking.farmer.user.phone,
        'status': booking.status,
        'called_at': booking.called_at.isoformat() if booking.called_at else None,
        'serving_at': booking.serving_at.isoformat() if booking.serving_at else None,
        'people_ahead': waiting_index if waiting_index is not None else 0,
        'estimated_wait_minutes': (waiting_index * avg_service_minutes) if waiting_index is not None else 0,
    }


def get_queue_status(slot_id, requesting_user=None):
    slot = Slot.objects.select_related('centre').filter(pk=slot_id).first()
    if not slot:
        raise NotFoundException('Procurement slot not found.')

    if requesting_user is not None:
        if requesting_user.role == Roles.FARMER:
            has_booking = Booking.objects.filter(slot=slot, farmer__user=requesting_user).exists()
            if not has_booking:
                raise PermissionDeniedException('You can only view the queue for a slot you have booked.')
        elif requesting_user.role == Roles.STAFF:
            ensure_centre_access(requesting_user, slot.centre_id)

    avg_minutes = get_average_service_minutes(slot.centre_id)
    bookings = list(
        Booking.objects.select_related('farmer__user')
        .filter(slot=slot)
        .order_by('token_sequence')
    )

    waiting = [b for b in bookings if b.status == BookingStatus.WAITING]
    confirmed = [b for b in bookings if b.status == BookingStatus.CONFIRMED]
    in_service = [b for b in bookings if b.status in BookingStatus.IN_SERVICE]
    history = [b for b in bookings if b.status in BookingStatus.TERMINAL]

    return {
        'slot': {
            'id': slot.id,
            'centre_id': slot.centre_id,
            'date': slot.date.isoformat(),
            'start_time': slot.start_time.strftime('%H:%M:%S'),
            'end_time': slot.end_time.strftime('%H:%M:%S'),
            'max_farmers': slot.max_farmers,
            'booked_count': slot.booked_count,
            'max_concurrent_serving': slot.max_concurrent_serving,
            'current_token': slot.current_token,
            'is_active': slot.is_active,
        },
        'centre': {
            'id': slot.centre.id,
            'code': slot.centre.code,
            'name': slot.centre.name,
            'location': slot.centre.location,
        },
        'current_token': slot.current_token,
        'average_service_minutes': avg_minutes,
        'currently_serving': [_brief_booking(b, avg_minutes) for b in in_service],
        'waiting': [_brief_booking(b, avg_minutes, idx) for idx, b in enumerate(waiting)],
        'confirmed': [_brief_booking(b, avg_minutes) for b in confirmed],
        'history': [_brief_booking(b, avg_minutes) for b in history],
        'waiting_count': len(waiting),
        'confirmed_count': len(confirmed),
    }


@transaction.atomic
def call_next(slot_id, actor):
    slot = Slot.objects.select_for_update().select_related('centre').filter(pk=slot_id).first()
    if not slot:
        raise NotFoundException('Procurement slot not found.')

    ensure_centre_access(actor, slot.centre_id)

    locked_bookings = list(
        Booking.objects.select_for_update()
        .select_related('farmer__user')
        .filter(slot=slot, status__in=BookingStatus.ACTIVE)
        .order_by('token_sequence')
    )

    active_service_count = sum(1 for b in locked_bookings if b.status in BookingStatus.IN_SERVICE)
    if active_service_count >= slot.max_concurrent_serving:
        raise ConflictException(
            'A farmer is already called or being served at this counter. '
            'Complete procurement or mark no-show before calling next.'
        )

    next_booking = next((b for b in locked_bookings if b.status == BookingStatus.WAITING), None)
    if not next_booking:
        raise ConflictException('There are no farmers waiting in this queue.')

    next_booking.status = BookingStatus.CALLED
    next_booking.called_at = timezone.now()
    next_booking.save(update_fields=['status', 'called_at', 'updated_at'])

    slot.current_token = next_booking.token_number
    slot.save(update_fields=['current_token', 'updated_at'])

    notify(
        user_id=next_booking.farmer.user_id,
        notification_type=NotificationType.FARMER_CALLED,
        title="You've Been Called!",
        message=f'Token {next_booking.token_number} has been called at {slot.centre.name}. Please proceed to the counter.',
        metadata={'booking_id': next_booking.id, 'slot_id': slot.id, 'token_number': next_booking.token_number},
    )
    log_audit(
        actor=actor,
        action='booking_called',
        resource_type='booking',
        resource_id=next_booking.id,
        details={'slot_id': slot.id, 'token_number': next_booking.token_number},
    )

    called_payload = {
        'booking_id': next_booking.id,
        'slot_id': slot.id,
        'token_number': next_booking.token_number,
        'farmer_name': next_booking.farmer.user.full_name,
        'status': BookingStatus.CALLED,
    }
    farmer_user_id = next_booking.farmer.user_id
    transaction.on_commit(lambda sid=slot.id: broadcast_queue_update(sid, get_queue_status(sid)))
    transaction.on_commit(
        lambda sid=slot.id, uid=farmer_user_id, payload=called_payload: broadcast_booking_called(sid, uid, payload)
    )

    return BookingSerializer(next_booking).data


@transaction.atomic
def mark_serving(booking_id, actor):
    booking = (
        Booking.objects.select_for_update()
        .select_related('farmer__user', 'centre', 'slot')
        .filter(pk=booking_id)
        .first()
    )
    if not booking:
        raise NotFoundException('Booking not found.')

    ensure_centre_access(actor, booking.centre_id)
    _validate_transition(booking, BookingStatus.SERVING)

    booking.status = BookingStatus.SERVING
    booking.serving_at = timezone.now()
    booking.save(update_fields=['status', 'serving_at', 'updated_at'])

    notify(
        user_id=booking.farmer.user_id,
        notification_type=NotificationType.FARMER_SERVING,
        title='Counter Service Started',
        message=f'Your token {booking.token_number} is now being served at {booking.centre.name}.',
        metadata={'booking_id': booking.id, 'slot_id': booking.slot_id, 'token_number': booking.token_number},
    )
    log_audit(
        actor=actor,
        action='booking_serving',
        resource_type='booking',
        resource_id=booking.id,
        details={'token_number': booking.token_number},
    )
    _schedule_queue_broadcast(booking.slot_id)
    return BookingSerializer(booking).data


@transaction.atomic
def mark_no_show(booking_id, actor):
    booking = (
        Booking.objects.select_for_update()
        .select_related('farmer__user', 'centre', 'slot')
        .filter(pk=booking_id)
        .first()
    )
    if not booking:
        raise NotFoundException('Booking not found.')

    ensure_centre_access(actor, booking.centre_id)
    _validate_transition(booking, BookingStatus.NO_SHOW)

    booking.status = BookingStatus.NO_SHOW
    booking.no_show_at = timezone.now()
    booking.save(update_fields=['status', 'no_show_at', 'updated_at'])

    slot = Slot.objects.select_for_update().get(pk=booking.slot_id)
    if slot.current_token == booking.token_number:
        slot.current_token = None
        slot.save(update_fields=['current_token', 'updated_at'])

    notify(
        user_id=booking.farmer.user_id,
        notification_type=NotificationType.BOOKING_NO_SHOW,
        title='Marked as No-Show',
        message=f'Token {booking.token_number} was marked as no-show because the counter window elapsed.',
        metadata={'booking_id': booking.id, 'slot_id': booking.slot_id, 'token_number': booking.token_number},
    )
    log_audit(
        actor=actor,
        action='booking_no_show',
        resource_type='booking',
        resource_id=booking.id,
        details={'token_number': booking.token_number},
    )
    _schedule_queue_broadcast(booking.slot_id)
    return BookingSerializer(booking).data

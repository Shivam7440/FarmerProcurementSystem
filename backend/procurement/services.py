import csv
from datetime import date as date_cls
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone

from accounts.models import FarmerProfile
from accounts.permissions import ensure_centre_access, get_assigned_centre_ids
from core.audit import log_audit
from core.constants import BookingStatus, NotificationType, PaymentStatus, Roles
from core.exceptions import (
    ConflictException,
    NotFoundException,
    PermissionDeniedException,
    ValidationException,
)
from procurement.models import CropPrice, Procurement, ProcurementCentre, Slot
from procurement.serializers import (
    CentreCreateSerializer,
    CentreUpdateSerializer,
    CropPriceCreateSerializer,
    CropPriceSerializer,
    ProcurementCentreSerializer,
    ProcurementCreateSerializer,
    ProcurementSerializer,
    SlotCreateSerializer,
    SlotSerializer,
    SlotUpdateSerializer,
)
from queue_management.models import Booking

# ===========================================================================
# CENTRES
# ===========================================================================

def list_centres_queryset(keyword=None, is_active=None, district=None, ordering='name'):
    queryset = ProcurementCentre.objects.all()
    if keyword:
        queryset = queryset.filter(
            Q(name__icontains=keyword) | Q(location__icontains=keyword) | Q(code__icontains=keyword)
        )
    if is_active is not None:
        queryset = queryset.filter(is_active=is_active)
    if district:
        queryset = queryset.filter(district__icontains=district)
    allowed_orderings = {'name', '-name', 'created_at', '-created_at', 'code'}
    if ordering in allowed_orderings:
        queryset = queryset.order_by(ordering, 'id')
    return queryset


def get_active_centres():
    return ProcurementCentreSerializer(
        ProcurementCentre.objects.filter(is_active=True).order_by('name'),
        many=True,
    ).data


def get_centre(centre_id):
    centre = ProcurementCentre.objects.filter(pk=centre_id).first()
    if not centre:
        raise NotFoundException('Procurement centre not found.')
    return ProcurementCentreSerializer(centre).data


@transaction.atomic
def create_centre(data, actor):
    serializer = CentreCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    code = cleaned['code'].upper()
    name = cleaned['name'].strip()

    if cleaned['closing_time'] <= cleaned['opening_time']:
        raise ValidationException('Closing time must be after opening time.')
    if ProcurementCentre.objects.filter(code=code).exists():
        raise ConflictException(f"Centre code '{code}' already exists.")
    if ProcurementCentre.objects.filter(name__iexact=name).exists():
        raise ConflictException(f"A centre named '{name}' already exists.")

    centre = ProcurementCentre.objects.create(
        code=code,
        name=name,
        location=cleaned['location'].strip(),
        address=cleaned.get('address', '').strip(),
        district=cleaned.get('district', '').strip(),
        contact_number=cleaned['contact_number'].strip(),
        opening_time=cleaned['opening_time'],
        closing_time=cleaned['closing_time'],
        is_active=cleaned.get('is_active', True),
    )
    log_audit(
        actor=actor,
        action='centre_created',
        resource_type='centre',
        resource_id=centre.id,
        details={'code': centre.code, 'name': centre.name},
    )
    return ProcurementCentreSerializer(centre).data


@transaction.atomic
def update_centre(centre_id, data, actor):
    ensure_centre_access(actor, centre_id)
    serializer = CentreUpdateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    centre = ProcurementCentre.objects.select_for_update().filter(pk=centre_id).first()
    if not centre:
        raise NotFoundException('Procurement centre not found.')

    if 'name' in cleaned:
        name = cleaned['name'].strip()
        if ProcurementCentre.objects.filter(name__iexact=name).exclude(pk=centre.id).exists():
            raise ConflictException(f"A centre named '{name}' already exists.")
        centre.name = name

    for field in ['location', 'address', 'district', 'contact_number', 'opening_time', 'closing_time', 'is_active']:
        if field in cleaned:
            setattr(centre, field, cleaned[field].strip() if isinstance(cleaned[field], str) else cleaned[field])

    if centre.closing_time <= centre.opening_time:
        raise ValidationException('Closing time must be after opening time.')

    centre.save()
    log_audit(
        actor=actor,
        action='centre_updated',
        resource_type='centre',
        resource_id=centre.id,
        details={'updated_fields': list(cleaned.keys())},
    )
    return ProcurementCentreSerializer(centre).data


@transaction.atomic
def set_centre_status(centre_id, is_active, actor):
    ensure_centre_access(actor, centre_id)
    centre = ProcurementCentre.objects.select_for_update().filter(pk=centre_id).first()
    if not centre:
        raise NotFoundException('Procurement centre not found.')
    centre.is_active = bool(is_active)
    centre.save(update_fields=['is_active', 'updated_at'])
    log_audit(
        actor=actor,
        action='centre_status_changed',
        resource_type='centre',
        resource_id=centre.id,
        details={'is_active': centre.is_active},
    )
    return ProcurementCentreSerializer(centre).data


@transaction.atomic
def delete_centre(centre_id, actor):
    centre = ProcurementCentre.objects.select_for_update().filter(pk=centre_id).first()
    if not centre:
        raise NotFoundException('Procurement centre not found.')
    if Slot.objects.filter(centre=centre).exists() or Booking.objects.filter(centre=centre).exists():
        raise ConflictException('This centre has slots or bookings and cannot be deleted. Deactivate it instead.')
    centre.delete()
    log_audit(actor=actor, action='centre_deleted', resource_type='centre', resource_id=centre_id)


# ===========================================================================
# SLOTS
# ===========================================================================

def list_slots_queryset(user, centre_id=None, date_from=None, date_to=None, status_filter=None, ordering='date'):
    queryset = Slot.objects.select_related('centre')
    assigned = get_assigned_centre_ids(user)
    if assigned is not None:
        queryset = queryset.filter(centre_id__in=assigned)
    if centre_id:
        queryset = queryset.filter(centre_id=centre_id)
    if date_from:
        queryset = queryset.filter(date__gte=date_from)
    if date_to:
        queryset = queryset.filter(date__lte=date_to)
    if status_filter == 'ACTIVE':
        queryset = queryset.filter(is_active=True)
    elif status_filter == 'INACTIVE':
        queryset = queryset.filter(is_active=False)
    elif status_filter == 'FULL':
        from django.db.models import F
        queryset = queryset.filter(booked_count__gte=F('max_farmers'))

    allowed_orderings = {'date', '-date', 'start_time', '-start_time', 'created_at', '-created_at'}
    if ordering in allowed_orderings:
        queryset = queryset.order_by(ordering, 'start_time', 'id')
    return queryset


def get_available_slots(centre_id, target_date=None):
    centre = ProcurementCentre.objects.filter(pk=centre_id, is_active=True).first()
    if not centre:
        raise NotFoundException('Active procurement centre not found.')

    now = timezone.localtime()
    today = now.date()

    slots = Slot.objects.select_related('centre').filter(
        centre=centre,
        is_active=True,
        date__gte=today,
    )
    if target_date:
        slots = slots.filter(date=target_date)

    slots = slots.order_by('date', 'start_time')
    grouped = {}
    for slot in slots:
        if slot.date == today and slot.end_time <= now.time():
            continue
        date_key = slot.date.isoformat()
        grouped.setdefault(date_key, []).append(SlotSerializer(slot).data)

    return {
        'centre': ProcurementCentreSerializer(centre).data,
        'dates': [{'date': d, 'slots': s} for d, s in grouped.items()],
    }


@transaction.atomic
def create_slot(data, actor):
    serializer = SlotCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    ensure_centre_access(actor, cleaned['centre_id'])

    centre = ProcurementCentre.objects.select_for_update().filter(pk=cleaned['centre_id']).first()
    if not centre:
        raise NotFoundException('Procurement centre not found.')
    if not centre.is_active:
        raise ConflictException('Cannot create a slot for an inactive centre.')
    if cleaned['end_time'] <= cleaned['start_time']:
        raise ValidationException('End time must be after start time.')

    overlapping = Slot.objects.filter(
        centre=centre,
        date=cleaned['date'],
        start_time__lt=cleaned['end_time'],
        end_time__gt=cleaned['start_time'],
    ).first()
    if overlapping:
        raise ConflictException(
            f'This time range overlaps with an existing slot ({overlapping.start_time:%H:%M} - {overlapping.end_time:%H:%M}).'
        )

    slot = Slot.objects.create(
        centre=centre,
        date=cleaned['date'],
        start_time=cleaned['start_time'],
        end_time=cleaned['end_time'],
        max_farmers=cleaned['max_farmers'],
        max_concurrent_serving=cleaned.get('max_concurrent_serving', 1),
        is_active=cleaned.get('is_active', True),
    )
    log_audit(
        actor=actor,
        action='slot_created',
        resource_type='slot',
        resource_id=slot.id,
        details={'centre_id': centre.id, 'date': slot.date.isoformat(), 'max_farmers': slot.max_farmers},
    )
    return SlotSerializer(slot).data


@transaction.atomic
def update_slot(slot_id, data, actor):
    serializer = SlotUpdateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    slot = Slot.objects.select_for_update().select_related('centre').filter(pk=slot_id).first()
    if not slot:
        raise NotFoundException('Slot not found.')

    ensure_centre_access(actor, slot.centre_id)

    if 'max_farmers' in cleaned and cleaned['max_farmers'] < slot.booked_count:
        raise ConflictException(
            f'Cannot reduce capacity below current booked count ({slot.booked_count}).'
        )

    new_date = cleaned.get('date', slot.date)
    new_start = cleaned.get('start_time', slot.start_time)
    new_end = cleaned.get('end_time', slot.end_time)

    if (new_date != slot.date or new_start != slot.start_time or new_end != slot.end_time) and slot.booked_count > 0:
        raise ConflictException('Cannot change date or time of a slot that already has bookings.')

    if new_end <= new_start:
        raise ValidationException('End time must be after start time.')

    overlapping = (
        Slot.objects.filter(
            centre=slot.centre,
            date=new_date,
            start_time__lt=new_end,
            end_time__gt=new_start,
        )
        .exclude(pk=slot.id)
        .first()
    )
    if overlapping:
        raise ConflictException(
            f'This time range overlaps with an existing slot ({overlapping.start_time:%H:%M} - {overlapping.end_time:%H:%M}).'
        )

    for field in ['date', 'start_time', 'end_time', 'max_farmers', 'max_concurrent_serving', 'is_active']:
        if field in cleaned:
            setattr(slot, field, cleaned[field])
    slot.save()

    log_audit(
        actor=actor,
        action='slot_updated',
        resource_type='slot',
        resource_id=slot.id,
        details={'updated_fields': list(cleaned.keys())},
    )
    return SlotSerializer(slot).data


@transaction.atomic
def set_slot_status(slot_id, is_active, actor):
    slot = Slot.objects.select_for_update().filter(pk=slot_id).first()
    if not slot:
        raise NotFoundException('Slot not found.')
    ensure_centre_access(actor, slot.centre_id)
    slot.is_active = bool(is_active)
    slot.save(update_fields=['is_active', 'updated_at'])
    log_audit(
        actor=actor,
        action='slot_status_changed',
        resource_type='slot',
        resource_id=slot.id,
        details={'is_active': slot.is_active},
    )
    return SlotSerializer(slot).data


@transaction.atomic
def delete_slot(slot_id, actor):
    slot = Slot.objects.select_for_update().filter(pk=slot_id).first()
    if not slot:
        raise NotFoundException('Slot not found.')
    ensure_centre_access(actor, slot.centre_id)
    if slot.booked_count > 0 or Booking.objects.filter(slot=slot).exists():
        raise ConflictException('Cannot delete a slot with existing bookings. Deactivate it instead.')
    slot.delete()
    log_audit(actor=actor, action='slot_deleted', resource_type='slot', resource_id=slot_id)


# ===========================================================================
# CROP PRICES
# ===========================================================================

def list_crop_prices_queryset(crop_name=None):
    queryset = CropPrice.objects.select_related('created_by').all()
    if crop_name:
        queryset = queryset.filter(crop_name__icontains=crop_name)
    return queryset


def get_reference_price(crop_name, unit='Quintal', on_date=None):
    on_date = on_date or timezone.localdate()
    return (
        CropPrice.objects.filter(
            crop_name__iexact=crop_name.strip(),
            unit__iexact=unit.strip(),
            effective_from__lte=on_date,
        )
        .order_by('-effective_from', '-id')
        .first()
    )


def get_current_crop_prices():
    today = timezone.localdate()
    seen = set()
    latest = []
    for cp in CropPrice.objects.filter(effective_from__lte=today).order_by('crop_name', '-effective_from', '-id'):
        key = (cp.crop_name.lower(), cp.unit.lower())
        if key not in seen:
            seen.add(key)
            latest.append(cp)
    return CropPriceSerializer(latest, many=True).data


@transaction.atomic
def create_crop_price(data, actor):
    serializer = CropPriceCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    crop_name = cleaned['crop_name'].strip().title()
    unit = cleaned.get('unit', 'Quintal').strip()
    effective_from = cleaned['effective_from']

    if CropPrice.objects.filter(crop_name__iexact=crop_name, unit__iexact=unit, effective_from=effective_from).exists():
        raise ConflictException(
            f'A price for {crop_name} ({unit}) effective from {effective_from} already exists.'
        )

    cp = CropPrice.objects.create(
        crop_name=crop_name,
        unit=unit,
        price_per_unit=cleaned['price_per_unit'],
        effective_from=effective_from,
        notes=cleaned.get('notes', '').strip(),
        created_by=actor,
    )
    log_audit(
        actor=actor,
        action='crop_price_created',
        resource_type='crop_price',
        resource_id=cp.id,
        details={'crop_name': cp.crop_name, 'price_per_unit': str(cp.price_per_unit), 'effective_from': str(effective_from)},
    )
    return CropPriceSerializer(cp).data


# ===========================================================================
# PROCUREMENT
# ===========================================================================

def _next_receipt_number(centre, proc_date):
    prefix = f"RCP-{centre.code}-{proc_date:%Y%m%d}-"
    count_today = Procurement.objects.filter(centre=centre, procurement_date=proc_date).count() + 1
    candidate = f'{prefix}{count_today:04d}'
    while Procurement.objects.filter(receipt_number=candidate).exists():
        count_today += 1
        candidate = f'{prefix}{count_today:04d}'
    return candidate


@transaction.atomic
def create_procurement(data, actor):
    serializer = ProcurementCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    quantity = Decimal(cleaned['quantity'])
    if quantity <= 0:
        raise ValidationException('Quantity must be greater than zero.', errors={'quantity': ['Must be > 0.']})

    is_walk_in = bool(cleaned.get('is_walk_in', False))
    booking = None
    slot = None

    if not is_walk_in:
        booking_id = cleaned.get('booking_id')
        if not booking_id:
            raise ValidationException('booking_id is required unless recording a walk-in procurement.')
        booking = (
            Booking.objects.select_for_update()
            .select_related('farmer__user', 'centre', 'slot')
            .filter(pk=booking_id)
            .first()
        )
        if not booking:
            raise NotFoundException('Booking not found.')

        ensure_centre_access(actor, booking.centre_id)

        if booking.status != BookingStatus.SERVING:
            raise ConflictException(
                f"Cannot record procurement for booking in '{booking.status}' status. "
                "The farmer must be marked as serving first."
            )
        if Procurement.objects.filter(booking=booking).exists():
            raise ConflictException('A procurement record already exists for this booking.')

        farmer = booking.farmer
        centre = booking.centre
        slot = booking.slot
        proc_date = booking.booking_date
    else:
        farmer_id = cleaned.get('farmer_id')
        centre_id = cleaned.get('centre_id')
        if not farmer_id or not centre_id:
            raise ValidationException('farmer_id and centre_id are required for walk-in procurement.')
        ensure_centre_access(actor, centre_id)
        farmer = FarmerProfile.objects.select_related('user').filter(pk=farmer_id).first()
        if not farmer:
            raise NotFoundException('Farmer profile not found.')
        centre = ProcurementCentre.objects.filter(pk=centre_id).first()
        if not centre:
            raise NotFoundException('Procurement centre not found.')
        proc_date = timezone.localdate()

    crop_name = cleaned['crop_name'].strip().title()
    unit = cleaned.get('unit', 'Quintal').strip() or 'Quintal'
    ref_obj = get_reference_price(crop_name, unit, on_date=proc_date)
    reference_price = ref_obj.price_per_unit if ref_obj else None

    price_per_unit = cleaned.get('price_per_unit')
    if price_per_unit is None:
        if reference_price is None:
            raise ValidationException(
                f'No reference crop price found for {crop_name} ({unit}). Enter price_per_unit explicitly.',
                errors={'price_per_unit': ['Price per unit is required.']},
            )
        price_per_unit = reference_price
    else:
        price_per_unit = Decimal(price_per_unit)
        if price_per_unit <= 0:
            raise ValidationException('Price per unit must be positive.', errors={'price_per_unit': ['Must be > 0.']})
        if reference_price is not None:
            min_allowed = (reference_price * Decimal('0.50')).quantize(Decimal('0.01'))
            max_allowed = (reference_price * Decimal('2.00')).quantize(Decimal('0.01'))
            if price_per_unit < min_allowed or price_per_unit > max_allowed:
                raise ValidationException(
                    f'Price per unit must be within 50% to 200% of reference price ({reference_price}).',
                    errors={'price_per_unit': [f'Allowed range: {min_allowed} - {max_allowed}.']},
                )

    total_amount = (quantity * price_per_unit).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    receipt_number = _next_receipt_number(centre, proc_date)

    procurement = Procurement.objects.create(
        receipt_number=receipt_number,
        booking=booking,
        is_walk_in=is_walk_in,
        farmer=farmer,
        centre=centre,
        recorded_by=actor,
        crop_name=crop_name,
        quantity=quantity,
        unit=unit,
        reference_price=reference_price,
        price_per_unit=price_per_unit,
        total_amount=total_amount,
        paid_amount=Decimal('0.00'),
        payment_status=PaymentStatus.PENDING,
        quality_notes=cleaned.get('quality_notes', '').strip(),
        procurement_date=proc_date,
    )

    if booking is not None:
        booking.status = BookingStatus.COMPLETED
        booking.completed_at = timezone.now()
        booking.save(update_fields=['status', 'completed_at', 'updated_at'])

    from notifications.services import notify
    notify(
        user_id=farmer.user_id,
        notification_type=NotificationType.PROCUREMENT_COMPLETED,
        title='Procurement Completed',
        message=(
            f'Your procurement ({receipt_number}) of {quantity} {unit} {crop_name} '
            f'for ₹{total_amount} has been recorded.'
        ),
        metadata={'procurement_id': procurement.id, 'receipt_number': receipt_number},
    )

    log_audit(
        actor=actor,
        action='procurement_recorded',
        resource_type='procurement',
        resource_id=procurement.id,
        details={
            'receipt_number': receipt_number,
            'booking_id': booking.id if booking else None,
            'is_walk_in': is_walk_in,
            'crop_name': crop_name,
            'quantity': str(quantity),
            'price_per_unit': str(price_per_unit),
            'total_amount': str(total_amount),
        },
    )

    if slot is not None:
        from queue_management.broadcast import broadcast_queue_update
        from queue_management.services import get_queue_status
        slot_id = slot.id
        transaction.on_commit(lambda sid=slot_id: broadcast_queue_update(sid, get_queue_status(sid)))

    return get_procurement(procurement.id, actor)


def list_procurements_queryset(user, centre_id=None, farmer_id=None, payment_status=None, crop_name=None, date_from=None, date_to=None, q=None, ordering='-procurement_date'):
    queryset = Procurement.objects.select_related('farmer__user', 'centre', 'booking', 'recorded_by')

    if user.role == Roles.FARMER:
        queryset = queryset.filter(farmer__user=user)
    elif user.role == Roles.STAFF:
        assigned = get_assigned_centre_ids(user)
        queryset = queryset.filter(centre_id__in=assigned)

    if centre_id:
        queryset = queryset.filter(centre_id=centre_id)
    if farmer_id:
        queryset = queryset.filter(farmer_id=farmer_id)
    if payment_status:
        queryset = queryset.filter(payment_status=payment_status)
    if crop_name:
        queryset = queryset.filter(crop_name__iexact=crop_name)
    if date_from:
        queryset = queryset.filter(procurement_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(procurement_date__lte=date_to)
    if q:
        queryset = queryset.filter(
            Q(receipt_number__icontains=q)
            | Q(farmer__user__full_name__icontains=q)
            | Q(crop_name__icontains=q)
        )

    allowed_orderings = {
        'procurement_date',
        '-procurement_date',
        'total_amount',
        '-total_amount',
        'created_at',
        '-created_at',
    }
    if ordering in allowed_orderings:
        queryset = queryset.order_by(ordering, '-id')
    return queryset


def get_procurement(procurement_id, user):
    procurement = (
        Procurement.objects.select_related('farmer__user', 'centre', 'booking', 'recorded_by')
        .filter(pk=procurement_id)
        .first()
    )
    if not procurement:
        raise NotFoundException('Procurement record not found.')

    if user.role == Roles.FARMER and procurement.farmer.user_id != user.id:
        raise PermissionDeniedException('You do not have permission to view this procurement.')
    if user.role == Roles.STAFF:
        ensure_centre_access(user, procurement.centre_id)

    return ProcurementSerializer(procurement).data


def get_procurement_by_booking(booking_id, user):
    procurement = (
        Procurement.objects.select_related('farmer__user', 'centre', 'booking', 'recorded_by')
        .filter(booking_id=booking_id)
        .first()
    )
    if not procurement:
        return None
    if user.role == Roles.FARMER and procurement.farmer.user_id != user.id:
        raise PermissionDeniedException('You do not have permission to view this procurement.')
    if user.role == Roles.STAFF:
        ensure_centre_access(user, procurement.centre_id)
    return ProcurementSerializer(procurement).data


def get_receipt_data(procurement_id, user):
    from payments.serializers import PaymentEntrySerializer

    procurement = (
        Procurement.objects.select_related('farmer__user', 'centre', 'booking', 'recorded_by')
        .prefetch_related('payment_entries__recorded_by')
        .filter(pk=procurement_id)
        .first()
    )
    if not procurement:
        raise NotFoundException('Receipt not found.')

    if user.role == Roles.FARMER and procurement.farmer.user_id != user.id:
        raise PermissionDeniedException('You do not have permission to view this receipt.')
    if user.role == Roles.STAFF:
        ensure_centre_access(user, procurement.centre_id)

    data = ProcurementSerializer(procurement).data
    data['app_name'] = 'Smart Farmer Procurement & Queue Management System'
    data['centre_address'] = procurement.centre.address or procurement.centre.location
    data['centre_contact'] = procurement.centre.contact_number
    data['farmer_address'] = procurement.farmer.address
    data['payments'] = PaymentEntrySerializer(procurement.payment_entries.all(), many=True).data
    return data


def export_procurements_csv_response(user, **filters):
    queryset = list_procurements_queryset(user, **filters)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="procurements-{date_cls.today().isoformat()}.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Receipt Number',
        'Date',
        'Centre',
        'Farmer',
        'Phone',
        'Token',
        'Walk-In',
        'Crop',
        'Quantity',
        'Unit',
        'Rate (INR)',
        'Total Amount (INR)',
        'Paid Amount (INR)',
        'Payment Status',
    ])
    for item in queryset:
        writer.writerow([
            item.receipt_number,
            item.procurement_date.isoformat(),
            item.centre.name,
            item.farmer.user.full_name,
            item.farmer.user.phone,
            item.booking.token_number if item.booking else 'Walk-In',
            'Yes' if item.is_walk_in else 'No',
            item.crop_name,
            str(item.quantity),
            item.unit,
            str(item.price_per_unit),
            str(item.total_amount),
            str(item.paid_amount),
            item.payment_status,
        ])
    return response

import csv
from datetime import date as date_cls
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone

from accounts.permissions import ensure_centre_access, get_assigned_centre_ids
from core.audit import log_audit
from core.constants import NotificationType, PaymentStatus, Roles
from core.exceptions import (
    ConflictException,
    NotFoundException,
    PermissionDeniedException,
    ValidationException,
)
from notifications.services import notify
from payments.models import PaymentEntry
from payments.serializers import PaymentCreateSerializer, PaymentEntrySerializer
from procurement.models import Procurement


def _derive_payment_status(paid_amount, total_amount):
    if paid_amount <= Decimal('0.00'):
        return PaymentStatus.PENDING
    if paid_amount >= total_amount:
        return PaymentStatus.PAID
    return PaymentStatus.PARTIAL


@transaction.atomic
def record_payment_entry(data, actor, header_idempotency_key=None):
    serializer = PaymentCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    amount = Decimal(cleaned['amount'])
    if amount <= Decimal('0.00'):
        raise ValidationException(
            'Payment amount must be greater than zero.',
            errors={'amount': ['Amount must be greater than zero.']},
        )

    idempotency_key = (cleaned.get('idempotency_key') or header_idempotency_key or '').strip() or None
    transaction_id = (cleaned.get('transaction_id') or '').strip() or None

    if idempotency_key and PaymentEntry.objects.filter(idempotency_key=idempotency_key).exists():
        raise ConflictException('Duplicate payment submission detected (idempotency key already used).')

    if transaction_id and PaymentEntry.objects.filter(transaction_id=transaction_id).exists():
        raise ConflictException(f"Transaction ID '{transaction_id}' is already recorded.")

    procurement = (
        Procurement.objects.select_for_update()
        .select_related('farmer__user', 'centre')
        .filter(pk=cleaned['procurement_id'])
        .first()
    )
    if not procurement:
        raise NotFoundException('Procurement record not found.')

    ensure_centre_access(actor, procurement.centre_id)

    already_paid = procurement.payment_entries.aggregate(
        total=Coalesce(Sum('amount'), Decimal('0.00'))
    )['total']
    remaining = procurement.total_amount - already_paid

    if remaining <= Decimal('0.00'):
        raise ConflictException('This procurement is already fully paid.')

    if amount > remaining:
        raise ConflictException(
            f'Payment of ₹{amount} exceeds remaining outstanding balance of ₹{remaining}.'
        )

    entry = PaymentEntry.objects.create(
        procurement=procurement,
        farmer=procurement.farmer,
        centre=procurement.centre,
        recorded_by=actor,
        amount=amount,
        payment_method=cleaned['payment_method'],
        transaction_id=transaction_id,
        idempotency_key=idempotency_key,
        payment_date=cleaned.get('payment_date') or timezone.now(),
        notes=cleaned.get('notes', '').strip(),
    )

    new_paid = already_paid + amount
    new_status = _derive_payment_status(new_paid, procurement.total_amount)
    procurement.paid_amount = new_paid
    procurement.payment_status = new_status
    procurement.save(update_fields=['paid_amount', 'payment_status', 'updated_at'])

    notify(
        user_id=procurement.farmer.user_id,
        notification_type=NotificationType.PAYMENT_RECORDED,
        title='Payment Recorded',
        message=(
            f'Payment of ₹{amount} recorded for {procurement.receipt_number} '
            f'({new_status.upper()} — total paid ₹{new_paid} / ₹{procurement.total_amount}).'
        ),
        metadata={
            'procurement_id': procurement.id,
            'payment_entry_id': entry.id,
            'payment_status': new_status,
        },
    )
    log_audit(
        actor=actor,
        action='payment_recorded',
        resource_type='payment',
        resource_id=entry.id,
        details={
            'procurement_id': procurement.id,
            'amount': str(amount),
            'payment_method': entry.payment_method,
            'transaction_id': transaction_id,
            'new_status': new_status,
        },
    )

    return PaymentEntrySerializer(
        PaymentEntry.objects.select_related('procurement', 'farmer__user', 'centre', 'recorded_by').get(pk=entry.pk)
    ).data


def list_payments_queryset(user, centre_id=None, procurement_id=None, status_filter=None, payment_method=None, q=None, ordering='-payment_date'):
    queryset = PaymentEntry.objects.select_related('procurement', 'farmer__user', 'centre', 'recorded_by')

    if user.role == Roles.FARMER:
        queryset = queryset.filter(farmer__user=user)
    elif user.role == Roles.STAFF:
        assigned = get_assigned_centre_ids(user)
        queryset = queryset.filter(centre_id__in=assigned)

    if centre_id:
        queryset = queryset.filter(centre_id=centre_id)
    if procurement_id:
        queryset = queryset.filter(procurement_id=procurement_id)
    if status_filter:
        queryset = queryset.filter(procurement__payment_status=status_filter)
    if payment_method:
        queryset = queryset.filter(payment_method=payment_method)
    if q:
        queryset = queryset.filter(
            Q(transaction_id__icontains=q)
            | Q(procurement__receipt_number__icontains=q)
            | Q(farmer__user__full_name__icontains=q)
        )

    allowed_orderings = {'payment_date', '-payment_date', 'amount', '-amount', 'created_at', '-created_at'}
    if ordering in allowed_orderings:
        queryset = queryset.order_by(ordering, '-id')
    return queryset


def get_payment_entry(payment_id, user):
    entry = (
        PaymentEntry.objects.select_related('procurement', 'farmer__user', 'centre', 'recorded_by')
        .filter(pk=payment_id)
        .first()
    )
    if not entry:
        raise NotFoundException('Payment entry not found.')
    if user.role == Roles.FARMER and entry.farmer.user_id != user.id:
        raise PermissionDeniedException('You do not have permission to view this payment.')
    if user.role == Roles.STAFF:
        ensure_centre_access(user, entry.centre_id)
    return PaymentEntrySerializer(entry).data


def export_payments_csv_response(user, **filters):
    queryset = list_payments_queryset(user, **filters)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="payments-{date_cls.today().isoformat()}.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Payment ID',
        'Payment Date',
        'Receipt Number',
        'Centre',
        'Farmer',
        'Crop',
        'Installment Amount (INR)',
        'Method',
        'Transaction ID',
        'Procurement Total (INR)',
        'Total Paid (INR)',
        'Status',
    ])
    for entry in queryset:
        writer.writerow([
            entry.id,
            entry.payment_date.isoformat(),
            entry.procurement.receipt_number,
            entry.centre.name,
            entry.farmer.user.full_name,
            entry.procurement.crop_name,
            str(entry.amount),
            entry.payment_method,
            entry.transaction_id or '',
            str(entry.procurement.total_amount),
            str(entry.procurement.paid_amount),
            entry.procurement.payment_status,
        ])
    return response

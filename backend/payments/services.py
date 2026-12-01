import csv
from datetime import date as date_cls
from decimal import Decimal

from django.http import HttpResponse
from pymongo import ASCENDING, DESCENDING, ReturnDocument
from pymongo.errors import DuplicateKeyError

from accounts.permissions import ensure_centre_access, get_assigned_centre_ids
from core.audit import log_audit
from core.constants import NotificationType, PaymentStatus, Roles
from core.exceptions import (
    ConflictException,
    NotFoundException,
    PermissionDeniedException,
    ValidationException,
)
from core.mongo import (
    Collections,
    col,
    escape_regex,
    iso_dt,
    now_utc,
    parse_oid,
    str_id,
    to_dec128,
    to_decimal,
)
from notifications.services import notify
from payments.serializers import PaymentCreateSerializer


def _fmt_dec(val):
    return str(to_decimal(val).quantize(Decimal('0.01')))


def _derive_payment_status(paid_amount, total_amount):
    if paid_amount <= Decimal('0.00'):
        return PaymentStatus.PENDING
    if paid_amount >= total_amount:
        return PaymentStatus.PAID
    return PaymentStatus.PARTIAL


def serialize_payments(docs):
    if not docs:
        return []

    proc_ids = list({d['procurement_id'] for d in docs})
    farmer_ids = list({d['farmer_id'] for d in docs})
    centre_ids = list({d['centre_id'] for d in docs})
    recorder_ids = list({d['recorded_by_id'] for d in docs if d.get('recorded_by_id')})

    proc_map = {
        p['_id']: p
        for p in col(Collections.PROCUREMENTS).find({'_id': {'$in': proc_ids}})
    } if proc_ids else {}

    farmer_docs = list(col(Collections.FARMERS).find({'_id': {'$in': farmer_ids}})) if farmer_ids else []
    farmer_map = {f['_id']: f for f in farmer_docs}

    user_ids = list({f['user_id'] for f in farmer_docs} | set(recorder_ids))
    user_map = {
        u['_id']: u
        for u in col(Collections.USERS).find({'_id': {'$in': user_ids}}, {'full_name': 1})
    } if user_ids else {}

    centre_map = {
        c['_id']: c
        for c in col(Collections.CENTRES).find({'_id': {'$in': centre_ids}}, {'name': 1})
    } if centre_ids else {}

    out = []
    for entry in docs:
        proc = proc_map.get(entry['procurement_id'], {})
        farmer = farmer_map.get(entry['farmer_id'], {})
        f_user = user_map.get(farmer.get('user_id'), {})
        centre = centre_map.get(entry['centre_id'], {})
        rec = user_map.get(entry.get('recorded_by_id')) if entry.get('recorded_by_id') else None

        out.append({
            'id': str_id(entry['_id']),
            'procurement_id': str_id(entry['procurement_id']),
            'receipt_number': proc.get('receipt_number', ''),
            'farmer_id': str_id(entry['farmer_id']),
            'farmer_name': f_user.get('full_name', ''),
            'centre_id': str_id(entry['centre_id']),
            'centre_name': centre.get('name', ''),
            'crop_name': proc.get('crop_name', ''),
            'procurement_total': _fmt_dec(proc.get('total_amount', '0.00')),
            'procurement_paid': _fmt_dec(proc.get('paid_amount', '0.00')),
            'procurement_status': proc.get('payment_status', PaymentStatus.PENDING),
            'amount': _fmt_dec(entry['amount']),
            'payment_method': entry['payment_method'],
            'transaction_id': entry.get('transaction_id'),
            'idempotency_key': entry.get('idempotency_key'),
            'payment_date': iso_dt(entry['payment_date']),
            'notes': entry.get('notes', ''),
            'recorded_by_id': str_id(entry.get('recorded_by_id')),
            'recorded_by_name': rec.get('full_name', 'System') if rec else 'System',
            'created_at': iso_dt(entry['created_at']),
        })
    return out


def record_payment_entry(data, actor, header_idempotency_key=None):
    serializer = PaymentCreateSerializer(data=data)
    serializer.is_valid(raise_exception=True)
    cleaned = serializer.validated_data

    amount = Decimal(cleaned['amount']).quantize(Decimal('0.01'))
    if amount <= Decimal('0.00'):
        raise ValidationException(
            'Payment amount must be greater than zero.',
            errors={'amount': ['Amount must be greater than zero.']},
        )

    idempotency_key = (cleaned.get('idempotency_key') or header_idempotency_key or '').strip() or None
    transaction_id = (cleaned.get('transaction_id') or '').strip() or None

    if idempotency_key and col(Collections.PAYMENTS).find_one({'idempotency_key': idempotency_key}, {'_id': 1}):
        raise ConflictException('Duplicate payment submission detected (idempotency key already used).')

    if transaction_id and col(Collections.PAYMENTS).find_one({'transaction_id': transaction_id}, {'_id': 1}):
        raise ConflictException(f"Transaction ID '{transaction_id}' is already recorded.")

    proc_oid = parse_oid(cleaned['procurement_id'], not_found_message='Procurement record not found.')
    procurement = col(Collections.PROCUREMENTS).find_one({'_id': proc_oid})
    if not procurement:
        raise NotFoundException('Procurement record not found.')

    ensure_centre_access(actor, str(procurement['centre_id']))

    total_amount = to_decimal(procurement['total_amount']).quantize(Decimal('0.01'))
    already_paid = to_decimal(procurement.get('paid_amount', '0.00')).quantize(Decimal('0.01'))
    remaining = total_amount - already_paid

    if remaining <= Decimal('0.00'):
        raise ConflictException('This procurement is already fully paid.')
    if amount > remaining:
        raise ConflictException(
            f'Payment of ₹{amount} exceeds remaining outstanding balance of ₹{remaining}.'
        )

    now = now_utc()
    amount_dec128 = to_dec128(amount)
    updated_proc = col(Collections.PROCUREMENTS).find_one_and_update(
        {
            '_id': proc_oid,
            '$expr': {
                '$lte': [
                    {'$add': ['$paid_amount', amount_dec128]},
                    '$total_amount',
                ]
            },
        },
        {
            '$inc': {'paid_amount': amount_dec128},
            '$set': {'updated_at': now},
        },
        return_document=ReturnDocument.AFTER,
    )
    if not updated_proc:
        latest_proc = col(Collections.PROCUREMENTS).find_one({'_id': proc_oid}) or procurement
        latest_rem = to_decimal(latest_proc['total_amount']) - to_decimal(latest_proc.get('paid_amount', '0.00'))
        if latest_rem <= Decimal('0.00'):
            raise ConflictException('This procurement is already fully paid.')
        raise ConflictException(
            f'Payment of ₹{amount} exceeds remaining outstanding balance of ₹{latest_rem.quantize(Decimal("0.01"))}.'
        )

    pay_date = cleaned.get('payment_date') or now
    entry_doc = {
        'procurement_id': proc_oid,
        'farmer_id': procurement['farmer_id'],
        'centre_id': procurement['centre_id'],
        'recorded_by_id': getattr(actor, '_id', None) if actor else None,
        'amount': amount_dec128,
        'payment_method': cleaned['payment_method'],
        'transaction_id': transaction_id,
        'idempotency_key': idempotency_key,
        'payment_date': pay_date,
        'notes': cleaned.get('notes', '').strip(),
        'created_at': now,
        'updated_at': now,
    }

    try:
        res = col(Collections.PAYMENTS).insert_one(entry_doc)
    except DuplicateKeyError as exc:
        col(Collections.PROCUREMENTS).update_one(
            {'_id': proc_oid},
            {'$inc': {'paid_amount': to_dec128(-amount)}},
        )
        msg = str(exc)
        if 'idempotency_key' in msg:
            raise ConflictException('Duplicate payment submission detected (idempotency key already used).')
        if 'transaction_id' in msg:
            raise ConflictException(f"Transaction ID '{transaction_id}' is already recorded.")
        raise ConflictException('Duplicate payment submission detected.')
    except Exception:
        col(Collections.PROCUREMENTS).update_one(
            {'_id': proc_oid},
            {'$inc': {'paid_amount': to_dec128(-amount)}},
        )
        raise

    entry_doc['_id'] = res.inserted_id

    col(Collections.PROCUREMENTS).update_one(
        {'_id': proc_oid},
        [
            {
                '$set': {
                    'payment_status': {
                        '$cond': [
                            {'$gte': ['$paid_amount', '$total_amount']},
                            PaymentStatus.PAID,
                            {
                                '$cond': [
                                    {'$gt': ['$paid_amount', to_dec128('0.00')]},
                                    PaymentStatus.PARTIAL,
                                    PaymentStatus.PENDING,
                                ]
                            },
                        ]
                    },
                    'updated_at': now,
                }
            }
        ],
    )

    refreshed_proc = col(Collections.PROCUREMENTS).find_one({'_id': proc_oid})
    new_paid = to_decimal(refreshed_proc['paid_amount']).quantize(Decimal('0.01'))
    new_status = refreshed_proc['payment_status']

    farmer = col(Collections.FARMERS).find_one({'_id': procurement['farmer_id']}, {'user_id': 1}) or {}
    notify(
        user_id=str(farmer['user_id']),
        notification_type=NotificationType.PAYMENT_RECORDED,
        title='Payment Recorded',
        message=(
            f"Payment of ₹{amount} recorded for {procurement['receipt_number']} "
            f'({new_status.upper()} — total paid ₹{new_paid} / ₹{total_amount}).'
        ),
        metadata={
            'procurement_id': str(proc_oid),
            'payment_entry_id': str(entry_doc['_id']),
            'payment_status': new_status,
        },
    )
    log_audit(
        actor=actor,
        action='payment_recorded',
        resource_type='payment',
        resource_id=str(entry_doc['_id']),
        details={
            'procurement_id': str(proc_oid),
            'amount': str(amount),
            'payment_method': entry_doc['payment_method'],
            'transaction_id': transaction_id,
            'new_status': new_status,
        },
    )

    return serialize_payments([entry_doc])[0]


def list_payments_query(
    user,
    centre_id=None,
    procurement_id=None,
    status_filter=None,
    payment_method=None,
    q=None,
    ordering='-payment_date',
):
    query = {}

    if user.role == Roles.FARMER:
        fp_id = user.farmer_profile.get('id') if getattr(user, 'farmer_profile', None) else None
        query['farmer_id'] = parse_oid(fp_id) if fp_id else None
    elif user.role == Roles.STAFF:
        assigned = get_assigned_centre_ids(user)
        query['centre_id'] = {'$in': [parse_oid(cid) for cid in assigned]}

    if centre_id:
        c_oid = parse_oid(centre_id, field_name='centre_id')
        if 'centre_id' in query and isinstance(query['centre_id'], dict):
            if c_oid not in query['centre_id']['$in']:
                query['centre_id'] = {'$in': []}
            else:
                query['centre_id'] = c_oid
        else:
            query['centre_id'] = c_oid

    if procurement_id:
        query['procurement_id'] = parse_oid(procurement_id, field_name='procurement_id')

    if status_filter:
        matching_proc_ids = [
            p['_id']
            for p in col(Collections.PROCUREMENTS).find({'payment_status': status_filter}, {'_id': 1})
        ]
        if 'procurement_id' in query:
            if query['procurement_id'] not in matching_proc_ids:
                query['_id'] = {'$in': []}
        else:
            query['procurement_id'] = {'$in': matching_proc_ids}

    if payment_method:
        query['payment_method'] = payment_method

    if q:
        rx = {'$regex': escape_regex(q), '$options': 'i'}
        proc_matches = [p['_id'] for p in col(Collections.PROCUREMENTS).find({'receipt_number': rx}, {'_id': 1})]
        user_matches = [u['_id'] for u in col(Collections.USERS).find({'full_name': rx}, {'_id': 1})]
        farmer_matches = (
            [f['_id'] for f in col(Collections.FARMERS).find({'user_id': {'$in': user_matches}}, {'_id': 1})]
            if user_matches
            else []
        )
        or_clauses = [{'transaction_id': rx}]
        if proc_matches:
            or_clauses.append({'procurement_id': {'$in': proc_matches}})
        if farmer_matches:
            or_clauses.append({'farmer_id': {'$in': farmer_matches}})
        query['$or'] = or_clauses

    ordering_map = {
        'payment_date': [('payment_date', ASCENDING), ('_id', DESCENDING)],
        '-payment_date': [('payment_date', DESCENDING), ('_id', DESCENDING)],
        'amount': [('amount', ASCENDING), ('_id', DESCENDING)],
        '-amount': [('amount', DESCENDING), ('_id', DESCENDING)],
        'created_at': [('created_at', ASCENDING), ('_id', DESCENDING)],
        '-created_at': [('created_at', DESCENDING), ('_id', DESCENDING)],
    }
    sort_spec = ordering_map.get(ordering, [('payment_date', DESCENDING), ('_id', DESCENDING)])
    return col(Collections.PAYMENTS), query, sort_spec, serialize_payments


def get_payment_entry(payment_id, user):
    pay_oid = parse_oid(payment_id, not_found_message='Payment entry not found.')
    entry = col(Collections.PAYMENTS).find_one({'_id': pay_oid})
    if not entry:
        raise NotFoundException('Payment entry not found.')

    if user.role == Roles.FARMER:
        farmer = col(Collections.FARMERS).find_one({'_id': entry['farmer_id']}, {'user_id': 1})
        if not farmer or str(farmer['user_id']) != str(user.id):
            raise PermissionDeniedException('You do not have permission to view this payment.')
    elif user.role == Roles.STAFF:
        ensure_centre_access(user, str(entry['centre_id']))
    return serialize_payments([entry])[0]


def export_payments_csv_response(user, **filters):
    collection, query, sort_spec, serialize_fn = list_payments_query(user, **filters)
    docs = list(collection.find(query).sort(sort_spec))
    items = serialize_fn(docs)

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
    for item in items:
        writer.writerow([
            item['id'],
            item['payment_date'],
            item['receipt_number'],
            item['centre_name'],
            item['farmer_name'],
            item['crop_name'],
            item['amount'],
            item['payment_method'],
            item['transaction_id'] or '',
            item['procurement_total'],
            item['procurement_paid'],
            item['procurement_status'],
        ])
    return response

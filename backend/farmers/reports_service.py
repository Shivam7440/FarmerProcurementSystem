import csv
from datetime import date as date_cls
from datetime import datetime, time, timedelta
from datetime import timezone as dt_timezone
from decimal import Decimal

from django.http import HttpResponse
from django.utils import timezone
from pymongo import ASCENDING, DESCENDING

from core.constants import BookingStatus, PaymentStatus, Roles
from core.mongo import Collections, col, parse_date_obj, parse_oid, str_id, to_date_str, to_decimal


def _dec_str(val):
    return str(to_decimal(val).quantize(Decimal('0.01')))


def get_system_report(date_from=None, date_to=None, centre_id=None):
    booking_match = {}
    proc_match = {}
    pay_match = {}
    farmer_match = {'role': Roles.FARMER}
    centre_query = {}

    if centre_id:
        c_oid = parse_oid(centre_id, field_name='centre_id')
        booking_match['centre_id'] = c_oid
        proc_match['centre_id'] = c_oid
        pay_match['centre_id'] = c_oid
        centre_query['_id'] = c_oid

    d_from_str = to_date_str(date_from) if date_from else None
    d_to_str = to_date_str(date_to) if date_to else None

    if d_from_str or d_to_str:
        str_range = {}
        dt_range = {}
        tz = timezone.get_current_timezone()
        if d_from_str:
            str_range['$gte'] = d_from_str
            d_from = parse_date_obj(d_from_str)
            dt_range['$gte'] = timezone.make_aware(datetime.combine(d_from, time.min), tz).astimezone(dt_timezone.utc)
        if d_to_str:
            str_range['$lte'] = d_to_str
            d_to = parse_date_obj(d_to_str)
            dt_range['$lt'] = timezone.make_aware(datetime.combine(d_to + timedelta(days=1), time.min), tz).astimezone(dt_timezone.utc)
        booking_match['booking_date'] = dict(str_range)
        proc_match['procurement_date'] = dict(str_range)
        pay_match['payment_date'] = dict(dt_range)
        farmer_match['created_at'] = dict(dt_range)

    booking_counts = {'total': 0, 'completed': 0, 'cancelled': 0, 'no_show': 0}
    for row in col(Collections.BOOKINGS).aggregate([
        {'$match': booking_match},
        {'$group': {'_id': '$status', 'cnt': {'$sum': 1}}},
    ]):
        st = row['_id']
        cnt = int(row['cnt'])
        booking_counts['total'] += cnt
        if st in booking_counts:
            booking_counts[st] = cnt

    total_b = booking_counts['total']
    completion_rate = round((booking_counts['completed'] / total_b) * 100, 1) if total_b > 0 else 0.0

    proc_totals_rows = list(
        col(Collections.PROCUREMENTS).aggregate([
            {'$match': proc_match},
            {
                '$group': {
                    '_id': None,
                    'total_records': {'$sum': 1},
                    'total_quantity': {'$sum': '$quantity'},
                    'total_value': {'$sum': '$total_amount'},
                    'total_paid': {'$sum': '$paid_amount'},
                    'pending_amount': {'$sum': {'$subtract': ['$total_amount', '$paid_amount']}},
                }
            },
        ])
    )
    pt = proc_totals_rows[0] if proc_totals_rows else {}

    by_crop = [
        {
            'crop_name': row['_id'],
            'total_quantity': _dec_str(row['total_quantity']),
            'total_value': _dec_str(row['total_value']),
            'record_count': int(row['record_count']),
        }
        for row in col(Collections.PROCUREMENTS).aggregate([
            {'$match': proc_match},
            {
                '$group': {
                    '_id': '$crop_name',
                    'total_quantity': {'$sum': '$quantity'},
                    'total_value': {'$sum': '$total_amount'},
                    'record_count': {'$sum': 1},
                }
            },
            {'$sort': {'total_value': DESCENDING}},
        ])
    ]

    payment_status_breakdown = [
        {
            'status': row['_id'],
            'count': int(row['count']),
            'total_amount': _dec_str(row['total_amount']),
            'paid_amount': _dec_str(row['paid_amount']),
        }
        for row in col(Collections.PROCUREMENTS).aggregate([
            {'$match': proc_match},
            {
                '$group': {
                    '_id': '$payment_status',
                    'count': {'$sum': 1},
                    'total_amount': {'$sum': '$total_amount'},
                    'paid_amount': {'$sum': '$paid_amount'},
                }
            },
            {'$sort': {'_id': ASCENDING}},
        ])
    ]

    daily_volume = [
        {
            'date': row['_id'],
            'quantity': _dec_str(row['quantity']),
            'value': _dec_str(row['value']),
            'records': int(row['records']),
        }
        for row in col(Collections.PROCUREMENTS).aggregate([
            {'$match': proc_match},
            {
                '$group': {
                    '_id': '$procurement_date',
                    'quantity': {'$sum': '$quantity'},
                    'value': {'$sum': '$total_amount'},
                    'records': {'$sum': 1},
                }
            },
            {'$sort': {'_id': ASCENDING}},
        ])
    ]

    monthly_trend = [
        {
            'month': row['_id'],
            'quantity': _dec_str(row['quantity']),
            'value': _dec_str(row['value']),
            'records': int(row['records']),
        }
        for row in col(Collections.PROCUREMENTS).aggregate([
            {'$match': proc_match},
            {
                '$group': {
                    '_id': {'$substrBytes': ['$procurement_date', 0, 7]},
                    'quantity': {'$sum': '$quantity'},
                    'value': {'$sum': '$total_amount'},
                    'records': {'$sum': 1},
                }
            },
            {'$sort': {'_id': ASCENDING}},
        ])
    ]

    farmer_growth = [
        {
            'month': row['_id'],
            'registrations': int(row['registrations']),
        }
        for row in col(Collections.USERS).aggregate([
            {'$match': farmer_match},
            {
                '$group': {
                    '_id': {'$dateToString': {'format': '%Y-%m', 'date': '$created_at', 'timezone': 'Asia/Kolkata'}},
                    'registrations': {'$sum': 1},
                }
            },
            {'$sort': {'_id': ASCENDING}},
        ])
    ]

    booking_by_centre = {
        row['_id']: row
        for row in col(Collections.BOOKINGS).aggregate([
            {'$match': booking_match},
            {
                '$group': {
                    '_id': '$centre_id',
                    'booking_count': {'$sum': 1},
                    'completed_count': {
                        '$sum': {'$cond': [{'$eq': ['$status', BookingStatus.COMPLETED]}, 1, 0]}
                    },
                }
            },
        ])
    }
    proc_by_centre = {
        row['_id']: row
        for row in col(Collections.PROCUREMENTS).aggregate([
            {'$match': proc_match},
            {
                '$group': {
                    '_id': '$centre_id',
                    'procurement_quantity': {'$sum': '$quantity'},
                    'procurement_value': {'$sum': '$total_amount'},
                    'paid_amount': {'$sum': '$paid_amount'},
                }
            },
        ])
    }

    centre_breakdown = []
    for c in col(Collections.CENTRES).find(centre_query).sort([('name', ASCENDING)]):
        b_row = booking_by_centre.get(c['_id'], {})
        p_row = proc_by_centre.get(c['_id'], {})
        centre_breakdown.append({
            'centre_id': str_id(c['_id']),
            'centre_code': c['code'],
            'centre_name': c['name'],
            'is_active': bool(c.get('is_active', True)),
            'booking_count': int(b_row.get('booking_count', 0)),
            'completed_count': int(b_row.get('completed_count', 0)),
            'procurement_quantity': _dec_str(p_row.get('procurement_quantity', '0.00')),
            'procurement_value': _dec_str(p_row.get('procurement_value', '0.00')),
            'paid_amount': _dec_str(p_row.get('paid_amount', '0.00')),
        })

    pending_payment_count = col(Collections.PROCUREMENTS).count_documents({
        **proc_match,
        'payment_status': {'$ne': PaymentStatus.PAID},
    })

    return {
        'platform_totals': {
            'total_farmers': col(Collections.USERS).count_documents({'role': Roles.FARMER}),
            'total_staff': col(Collections.USERS).count_documents({'role': Roles.STAFF}),
            'total_centres': col(Collections.CENTRES).count_documents({}),
            'active_centres': col(Collections.CENTRES).count_documents({'is_active': True}),
        },
        'booking_summary': {
            **booking_counts,
            'completion_rate': completion_rate,
        },
        'procurement_summary': {
            'total_records': int(pt.get('total_records', 0)),
            'total_quantity': _dec_str(pt.get('total_quantity', '0.00')),
            'total_value': _dec_str(pt.get('total_value', '0.00')),
            'by_crop': by_crop,
        },
        'payment_summary': {
            'total_billed': _dec_str(pt.get('total_value', '0.00')),
            'total_paid_amount': _dec_str(pt.get('total_paid', '0.00')),
            'pending_amount': _dec_str(pt.get('pending_amount', '0.00')),
            'pending_count': pending_payment_count,
            'total_entries': col(Collections.PAYMENTS).count_documents(pay_match),
            'by_status': payment_status_breakdown,
        },
        'daily_volume': daily_volume,
        'monthly_trend': monthly_trend,
        'farmer_registration_growth': farmer_growth,
        'centre_breakdown': centre_breakdown,
        'filters': {'date_from': date_from, 'date_to': date_to, 'centre_id': centre_id},
        'generated_at': timezone.now().isoformat(),
    }


def export_report_csv_response(report_type='centre_performance', date_from=None, date_to=None, centre_id=None):
    report = get_system_report(date_from=date_from, date_to=date_to, centre_id=centre_id)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="analytics-{report_type}-{date_cls.today().isoformat()}.csv"'
    writer = csv.writer(response)

    if report_type == 'daily_volume':
        writer.writerow(['Date', 'Records', 'Quantity', 'Value (INR)'])
        for row in report['daily_volume']:
            writer.writerow([row['date'], row['records'], row['quantity'], row['value']])
    elif report_type == 'monthly_trend':
        writer.writerow(['Month', 'Records', 'Quantity', 'Value (INR)'])
        for row in report['monthly_trend']:
            writer.writerow([row['month'], row['records'], row['quantity'], row['value']])
    elif report_type == 'crop_distribution':
        writer.writerow(['Crop', 'Records', 'Total Quantity', 'Total Value (INR)'])
        for row in report['procurement_summary']['by_crop']:
            writer.writerow([row['crop_name'], row['record_count'], row['total_quantity'], row['total_value']])
    elif report_type == 'payment_status':
        writer.writerow(['Payment Status', 'Procurement Count', 'Total Billed (INR)', 'Total Paid (INR)'])
        for row in report['payment_summary']['by_status']:
            writer.writerow([row['status'], row['count'], row['total_amount'], row['paid_amount']])
    else:
        writer.writerow(['Centre Code', 'Centre Name', 'Bookings', 'Completed', 'Quantity', 'Procurement Value (INR)', 'Paid Amount (INR)'])
        for row in report['centre_breakdown']:
            writer.writerow([
                row['centre_code'],
                row['centre_name'],
                row['booking_count'],
                row['completed_count'],
                row['procurement_quantity'],
                row['procurement_value'],
                row['paid_amount'],
            ])

    return response

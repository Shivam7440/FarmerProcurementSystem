import csv
from datetime import date as date_cls
from decimal import Decimal

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import Coalesce, TruncDate, TruncMonth
from django.http import HttpResponse
from django.utils import timezone

from accounts.models import User
from core.constants import BookingStatus, PaymentStatus, Roles
from payments.models import PaymentEntry
from procurement.models import Procurement, ProcurementCentre


def get_system_report(date_from=None, date_to=None, centre_id=None):
    from queue_management.models import Booking

    bookings_qs = Booking.objects.all()
    proc_qs = Procurement.objects.all()
    pay_qs = PaymentEntry.objects.all()
    farmers_qs = User.objects.filter(role=Roles.FARMER)

    if centre_id:
        bookings_qs = bookings_qs.filter(centre_id=centre_id)
        proc_qs = proc_qs.filter(centre_id=centre_id)
        pay_qs = pay_qs.filter(centre_id=centre_id)

    if date_from:
        bookings_qs = bookings_qs.filter(booking_date__gte=date_from)
        proc_qs = proc_qs.filter(procurement_date__gte=date_from)
        pay_qs = pay_qs.filter(payment_date__date__gte=date_from)
        farmers_qs = farmers_qs.filter(created_at__date__gte=date_from)

    if date_to:
        bookings_qs = bookings_qs.filter(booking_date__lte=date_to)
        proc_qs = proc_qs.filter(procurement_date__lte=date_to)
        pay_qs = pay_qs.filter(payment_date__date__lte=date_to)
        farmers_qs = farmers_qs.filter(created_at__date__lte=date_to)

    booking_counts = bookings_qs.aggregate(
        total=Count('id'),
        completed=Count('id', filter=Q(status=BookingStatus.COMPLETED)),
        cancelled=Count('id', filter=Q(status=BookingStatus.CANCELLED)),
        no_show=Count('id', filter=Q(status=BookingStatus.NO_SHOW)),
    )
    total_b = booking_counts['total'] or 0
    completion_rate = round((booking_counts['completed'] / total_b) * 100, 1) if total_b > 0 else 0.0

    proc_totals = proc_qs.aggregate(
        total_records=Count('id'),
        total_quantity=Coalesce(Sum('quantity'), Decimal('0.00')),
        total_value=Coalesce(Sum('total_amount'), Decimal('0.00')),
        total_paid=Coalesce(Sum('paid_amount'), Decimal('0.00')),
        pending_amount=Coalesce(Sum(F('total_amount') - F('paid_amount')), Decimal('0.00')),
    )

    by_crop = [
        {
            'crop_name': row['crop_name'],
            'total_quantity': str(row['total_quantity']),
            'total_value': str(row['total_value']),
            'record_count': row['record_count'],
        }
        for row in proc_qs.values('crop_name')
        .annotate(
            total_quantity=Coalesce(Sum('quantity'), Decimal('0.00')),
            total_value=Coalesce(Sum('total_amount'), Decimal('0.00')),
            record_count=Count('id'),
        )
        .order_by('-total_value')
    ]

    payment_status_breakdown = [
        {
            'status': row['payment_status'],
            'count': row['count'],
            'total_amount': str(row['total_amount']),
            'paid_amount': str(row['paid_amount']),
        }
        for row in proc_qs.values('payment_status')
        .annotate(
            count=Count('id'),
            total_amount=Coalesce(Sum('total_amount'), Decimal('0.00')),
            paid_amount=Coalesce(Sum('paid_amount'), Decimal('0.00')),
        )
        .order_by('payment_status')
    ]

    daily_volume = [
        {
            'date': row['day'].isoformat(),
            'quantity': str(row['quantity']),
            'value': str(row['value']),
            'records': row['records'],
        }
        for row in proc_qs.annotate(day=TruncDate('procurement_date'))
        .values('day')
        .annotate(
            quantity=Coalesce(Sum('quantity'), Decimal('0.00')),
            value=Coalesce(Sum('total_amount'), Decimal('0.00')),
            records=Count('id'),
        )
        .order_by('day')
    ]

    monthly_trend = [
        {
            'month': row['month'].strftime('%Y-%m'),
            'quantity': str(row['quantity']),
            'value': str(row['value']),
            'records': row['records'],
        }
        for row in proc_qs.annotate(month=TruncMonth('procurement_date'))
        .values('month')
        .annotate(
            quantity=Coalesce(Sum('quantity'), Decimal('0.00')),
            value=Coalesce(Sum('total_amount'), Decimal('0.00')),
            records=Count('id'),
        )
        .order_by('month')
    ]

    farmer_growth = [
        {
            'month': row['month'].strftime('%Y-%m'),
            'registrations': row['registrations'],
        }
        for row in farmers_qs.annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(registrations=Count('id'))
        .order_by('month')
    ]

    centre_filter = Q()
    if centre_id:
        centre_filter = Q(id=centre_id)

    booking_date_q = Q()
    proc_date_q = Q()
    if date_from:
        booking_date_q &= Q(bookings__booking_date__gte=date_from)
        proc_date_q &= Q(procurements__procurement_date__gte=date_from)
    if date_to:
        booking_date_q &= Q(bookings__booking_date__lte=date_to)
        proc_date_q &= Q(procurements__procurement_date__lte=date_to)

    centres_agg = ProcurementCentre.objects.filter(centre_filter).annotate(
        booking_count=Count('bookings', filter=booking_date_q, distinct=True),
        completed_count=Count(
            'bookings',
            filter=booking_date_q & Q(bookings__status=BookingStatus.COMPLETED),
            distinct=True,
        ),
        procurement_quantity=Coalesce(Sum('procurements__quantity', filter=proc_date_q), Decimal('0.00')),
        procurement_value=Coalesce(Sum('procurements__total_amount', filter=proc_date_q), Decimal('0.00')),
        paid_amount=Coalesce(Sum('procurements__paid_amount', filter=proc_date_q), Decimal('0.00')),
    ).order_by('name')

    centre_breakdown = [
        {
            'centre_id': c.id,
            'centre_code': c.code,
            'centre_name': c.name,
            'is_active': c.is_active,
            'booking_count': c.booking_count,
            'completed_count': c.completed_count,
            'procurement_quantity': str(c.procurement_quantity),
            'procurement_value': str(c.procurement_value),
            'paid_amount': str(c.paid_amount),
        }
        for c in centres_agg
    ]

    pending_payment_count = proc_qs.exclude(payment_status=PaymentStatus.PAID).count()

    return {
        'platform_totals': {
            'total_farmers': User.objects.filter(role=Roles.FARMER).count(),
            'total_staff': User.objects.filter(role=Roles.STAFF).count(),
            'total_centres': ProcurementCentre.objects.count(),
            'active_centres': ProcurementCentre.objects.filter(is_active=True).count(),
        },
        'booking_summary': {
            **booking_counts,
            'completion_rate': completion_rate,
        },
        'procurement_summary': {
            'total_records': proc_totals['total_records'],
            'total_quantity': str(proc_totals['total_quantity']),
            'total_value': str(proc_totals['total_value']),
            'by_crop': by_crop,
        },
        'payment_summary': {
            'total_billed': str(proc_totals['total_value']),
            'total_paid_amount': str(proc_totals['total_paid']),
            'pending_amount': str(proc_totals['pending_amount']),
            'pending_count': pending_payment_count,
            'total_entries': pay_qs.count(),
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

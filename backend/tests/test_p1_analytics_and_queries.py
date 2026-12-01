from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from accounts.services import issue_tokens_for_user
from core.models import AuditLog
from procurement.services import create_procurement


def _auth(client, user):
    tokens = issue_tokens_for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")


@pytest.mark.django_db
def test_analytics_csv_audit_logs_and_crop_price_history(
    api_client, admin_user, staff_ldh, farmers, centres, crop_prices
):
    # Walk-in procurement recorded under initial price
    proc = create_procurement(
        {
            'is_walk_in': True,
            'farmer_id': farmers['f1'].id,
            'centre_id': centres['ldh'].id,
            'crop_name': 'Wheat',
            'quantity': '5.00',
            'unit': 'Quintal',
        },
        staff_ldh,
    )
    assert Decimal(proc['total_amount']) == Decimal('11375.00')

    # Admin updates Wheat price for tomorrow — historical procurement stays 2275.00 / 11375.00
    _auth(api_client, admin_user)
    tomorrow = (timezone.localdate() + timedelta(days=1)).isoformat()
    cp_res = api_client.post('/api/v1/crop-prices/', {
        'crop_name': 'Wheat',
        'unit': 'Quintal',
        'price_per_unit': '2400.00',
        'effective_from': tomorrow,
    }, format='json')
    assert cp_res.status_code == 201

    proc_detail = api_client.get(f"/api/v1/procurement/{proc['id']}/").json()['data']
    assert Decimal(proc_detail['price_per_unit']) == Decimal('2275.00')
    assert Decimal(proc_detail['total_amount']) == Decimal('11375.00')

    # Analytics matches DB
    rep = api_client.get('/api/v1/farmers/reports/')
    assert rep.status_code == 200
    rep_data = rep.json()['data']
    assert Decimal(rep_data['procurement_summary']['total_value']) == Decimal('11375.00')
    assert rep_data['procurement_summary']['total_records'] == 1

    # CSV exports
    assert api_client.get('/api/v1/procurement/export/').status_code == 200
    assert api_client.get('/api/v1/payments/export/').status_code == 200
    csv_rep = api_client.get('/api/v1/farmers/reports/export/?report_type=crop_distribution')
    assert csv_rep.status_code == 200
    assert b'Wheat' in csv_rep.content

    # Audit logs recorded
    assert AuditLog.objects.filter(action='procurement_recorded').exists()
    assert AuditLog.objects.filter(action='crop_price_created').exists()
    audit_res = api_client.get('/api/v1/audit-logs/')
    assert audit_res.status_code == 200
    assert audit_res.json()['data']['count'] >= 2


@pytest.mark.django_db
def test_list_endpoints_avoid_n_plus_1_queries(
    api_client, admin_user, django_assert_num_queries, staff_ldh, farmers, centres, crop_prices
):
    for i in range(5):
        create_procurement(
            {
                'is_walk_in': True,
                'farmer_id': farmers['f1'].id if i % 2 == 0 else farmers['f2'].id,
                'centre_id': centres['ldh'].id,
                'crop_name': 'Wheat',
                'quantity': '2.00',
                'unit': 'Quintal',
            },
            staff_ldh,
        )

    _auth(api_client, admin_user)
    with django_assert_num_queries(3):
        res = api_client.get('/api/v1/procurement/')
        assert res.status_code == 200
        assert res.json()['data']['count'] == 5

    with django_assert_num_queries(3):
        dir_res = api_client.get('/api/v1/farmers/directory/')
        assert dir_res.status_code == 200
        assert dir_res.json()['data']['count'] == 2

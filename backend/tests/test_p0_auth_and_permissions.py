import pytest

from accounts.services import issue_tokens_for_user
from queue_management.services import create_booking


def _auth(client, user):
    tokens = issue_tokens_for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return tokens


@pytest.mark.django_db
def test_farmer_registration_login_refresh_and_logout(api_client):
    res = api_client.post('/api/v1/auth/register/', {
        'full_name': 'Baldev Singh',
        'email': 'baldev@example.com',
        'phone': '9876543211',
        'password': 'Password123',
        'village': 'Doraha',
        'district': 'Ludhiana',
    }, format='json')
    assert res.status_code == 201
    body = res.json()
    assert body['success'] is True
    assert body['data']['user']['role'] == 'FARMER'
    refresh_1 = body['data']['tokens']['refresh']

    dup = api_client.post('/api/v1/auth/register/', {
        'full_name': 'Baldev 2',
        'email': 'baldev@example.com',
        'phone': '9876543299',
        'password': 'Password123',
        'village': 'Doraha',
        'district': 'Ludhiana',
    }, format='json')
    assert dup.status_code == 409

    # Login via phone
    login_res = api_client.post('/api/v1/auth/login/', {
        'identifier': '9876543211',
        'password': 'Password123',
    }, format='json')
    assert login_res.status_code == 200

    # Farmers rejected on staff-login
    staff_login = api_client.post('/api/v1/auth/staff-login/', {
        'identifier': 'baldev@example.com',
        'password': 'Password123',
    }, format='json')
    assert staff_login.status_code == 401

    # Refresh token rotation + old token blacklisted
    ref_res = api_client.post('/api/v1/auth/refresh/', {'refresh': refresh_1}, format='json')
    assert ref_res.status_code == 200
    refresh_2 = ref_res.json()['data']['tokens']['refresh']
    assert refresh_2 != refresh_1

    reused_res = api_client.post('/api/v1/auth/refresh/', {'refresh': refresh_1}, format='json')
    assert reused_res.status_code == 401

    # Logout blacklists refresh_2
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {ref_res.json()['data']['tokens']['access']}")
    out_res = api_client.post('/api/v1/auth/logout/', {'refresh': refresh_2}, format='json')
    assert out_res.status_code == 200
    after_out = api_client.post('/api/v1/auth/refresh/', {'refresh': refresh_2}, format='json')
    assert after_out.status_code == 401


@pytest.mark.django_db
def test_deactivated_user_rejected_and_login_rate_limit(api_client, admin_user, farmers):
    f1_user = farmers['f1'].user
    tokens = _auth(api_client, f1_user)

    # Admin deactivates farmer
    _auth(api_client, admin_user)
    res = api_client.put(f'/api/v1/auth/admin/users/{f1_user.id}/status/', {'is_active': False}, format='json')
    assert res.status_code == 200

    # Farmer cannot access API with existing access token, nor refresh, nor login
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    assert api_client.get('/api/v1/auth/me/').status_code == 401

    api_client.credentials()
    assert api_client.post('/api/v1/auth/refresh/', {'refresh': tokens['refresh']}, format='json').status_code == 401
    assert api_client.post('/api/v1/auth/login/', {'identifier': f1_user.email, 'password': 'Password123'}, format='json').status_code == 401

    # Login rate limit (10/minute)
    for _ in range(10):
        api_client.post('/api/v1/auth/login/', {'identifier': 'nobody@test.in', 'password': 'bad'}, format='json')
    throttled = api_client.post('/api/v1/auth/login/', {'identifier': 'nobody@test.in', 'password': 'bad'}, format='json')
    assert throttled.status_code == 429


@pytest.mark.django_db
def test_ownership_and_centre_scoping(api_client, farmers, staff_ldh, staff_jld, future_slots, centres):
    b1 = create_booking(farmers['f1'].user, {'slot_id': future_slots['ldh'].id})

    # Farmer 2 cannot view Farmer 1's booking or queue
    _auth(api_client, farmers['f2'].user)
    assert api_client.get(f"/api/v1/bookings/{b1['id']}/").status_code == 403
    assert api_client.get(f"/api/v1/queue/status/?slot_id={future_slots['ldh'].id}").status_code == 403

    # Staff at Jalandhar cannot call next, open check-in, or edit Ludhiana slot/centre
    _auth(api_client, staff_jld)
    assert api_client.post('/api/v1/queue/call-next/', {'slot_id': future_slots['ldh'].id}, format='json').status_code == 403
    assert api_client.put(f"/api/v1/centres/{centres['ldh'].id}/", {'location': 'Hacked'}, format='json').status_code == 403
    assert api_client.post('/api/v1/centres/', {
        'code': 'ASR', 'name': 'Amritsar', 'location': 'GT Rd', 'contact_number': '9815000009'
    }, format='json').status_code == 403

    # Staff at Ludhiana CAN view Ludhiana queue
    _auth(api_client, staff_ldh)
    assert api_client.get(f"/api/v1/queue/status/?slot_id={future_slots['ldh'].id}").status_code == 200

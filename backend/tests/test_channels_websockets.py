import pytest
from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.db import connections

from accounts.services import issue_tokens_for_user
from config.asgi import application
from queue_management.services import call_next, check_in_booking, create_booking


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_websocket_auth_authorization_and_realtime_broadcasts(
    farmers, staff_ldh, staff_jld, future_slots
):
    slot_ldh = future_slots['ldh']
    f1_user = farmers['f1'].user
    f2_user = farmers['f2'].user

    booking = await database_sync_to_async(create_booking)(f1_user, {'slot_id': slot_ldh.id})
    await database_sync_to_async(check_in_booking)(booking['id'], f1_user)

    f1_token = (await database_sync_to_async(issue_tokens_for_user)(f1_user))['access']
    f2_token = (await database_sync_to_async(issue_tokens_for_user)(f2_user))['access']
    staff_ldh_token = (await database_sync_to_async(issue_tokens_for_user)(staff_ldh))['access']
    staff_jld_token = (await database_sync_to_async(issue_tokens_for_user)(staff_jld))['access']

    bad_comm = WebsocketCommunicator(application, f'/ws/v1/queue/{slot_ldh.id}/?token=invalid')
    connected, code = await bad_comm.connect()
    assert not connected
    assert code == 4401

    f2_comm = WebsocketCommunicator(application, f'/ws/v1/queue/{slot_ldh.id}/?token={f2_token}')
    connected, code = await f2_comm.connect()
    assert not connected
    assert code == 4403

    jld_comm = WebsocketCommunicator(application, f'/ws/v1/queue/{slot_ldh.id}/?token={staff_jld_token}')
    connected, code = await jld_comm.connect()
    assert not connected
    assert code == 4403

    f1_queue_comm = WebsocketCommunicator(application, f'/ws/v1/queue/{slot_ldh.id}/?token={f1_token}')
    connected, _ = await f1_queue_comm.connect()
    assert connected
    snap = await f1_queue_comm.receive_json_from()
    assert snap['type'] == 'queue_updated'
    assert snap['data']['waiting_count'] == 1

    f1_notif_comm = WebsocketCommunicator(
        application,
        '/ws/v1/notifications/',
        subprotocols=['bearer', f1_token],
    )
    connected, subproto = await f1_notif_comm.connect()
    assert connected
    assert subproto == 'bearer'
    notif_snap = await f1_notif_comm.receive_json_from()
    assert notif_snap['type'] == 'notification_snapshot'

    staff_comm = WebsocketCommunicator(application, f'/ws/v1/queue/{slot_ldh.id}/?token={staff_ldh_token}')
    connected, _ = await staff_comm.connect()
    assert connected
    await staff_comm.receive_json_from()

    await database_sync_to_async(call_next)(slot_ldh.id, staff_ldh)

    q_events = [await f1_queue_comm.receive_json_from(), await f1_queue_comm.receive_json_from()]
    event_types = {ev['type'] for ev in q_events}
    assert 'queue_updated' in event_types
    assert 'booking_called' in event_types

    n_events = [await f1_notif_comm.receive_json_from(), await f1_notif_comm.receive_json_from()]
    n_types = {ev['type'] for ev in n_events}
    assert 'notification_created' in n_types
    assert 'booking_called' in n_types

    await f1_queue_comm.disconnect()
    await f1_notif_comm.disconnect()
    await staff_comm.disconnect()
    await database_sync_to_async(connections.close_all)()

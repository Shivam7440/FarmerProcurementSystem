from pymongo import ASCENDING, DESCENDING, IndexModel

from core.constants import BookingStatus
from core.mongo import Collections, get_db


def ensure_indexes():
    db = get_db()

    specs = {
        Collections.USERS: [
            IndexModel([('email', ASCENDING)], unique=True, name='uq_users_email'),
            IndexModel([('phone', ASCENDING)], unique=True, name='uq_users_phone'),
            IndexModel([('role', ASCENDING), ('is_active', ASCENDING)], name='idx_users_role_active'),
            IndexModel([('created_at', DESCENDING)], name='idx_users_created'),
        ],
        Collections.FARMERS: [
            IndexModel([('user_id', ASCENDING)], unique=True, name='uq_farmers_user'),
            IndexModel([('district', ASCENDING)], name='idx_farmers_district'),
            IndexModel([('village', ASCENDING)], name='idx_farmers_village'),
        ],
        Collections.STAFF: [
            IndexModel([('user_id', ASCENDING)], unique=True, name='uq_staff_user'),
            IndexModel([('assigned_centre_ids', ASCENDING)], name='idx_staff_centres'),
        ],
        Collections.CENTRES: [
            IndexModel([('code', ASCENDING)], unique=True, name='uq_centre_code'),
            IndexModel([('name_lower', ASCENDING)], unique=True, name='uq_centre_name_lower'),
            IndexModel([('is_active', ASCENDING), ('name', ASCENDING)], name='idx_centre_active_name'),
            IndexModel([('district', ASCENDING)], name='idx_centre_district'),
        ],
        Collections.SLOTS: [
            IndexModel(
                [('centre_id', ASCENDING), ('date', ASCENDING), ('start_time', ASCENDING)],
                unique=True,
                name='uq_slot_centre_date_start',
            ),
            IndexModel([('date', ASCENDING), ('is_active', ASCENDING)], name='idx_slot_date_active'),
        ],
        Collections.QUEUE_COUNTERS: [
            IndexModel([('slot_id', ASCENDING)], name='idx_counter_slot'),
        ],
        Collections.BOOKINGS: [
            IndexModel(
                [('slot_id', ASCENDING), ('token_sequence', ASCENDING)],
                unique=True,
                name='uq_booking_slot_seq',
            ),
            IndexModel(
                [('slot_id', ASCENDING), ('token_number', ASCENDING)],
                unique=True,
                name='uq_booking_slot_token',
            ),
            IndexModel(
                [('farmer_id', ASCENDING), ('slot_id', ASCENDING)],
                unique=True,
                partialFilterExpression={'status': {'$in': list(BookingStatus.ACTIVE)}},
                name='uq_active_booking_farmer_slot',
            ),
            IndexModel(
                [('slot_id', ASCENDING), ('status', ASCENDING), ('token_sequence', ASCENDING)],
                name='idx_booking_queue',
            ),
            IndexModel(
                [('farmer_id', ASCENDING), ('booking_date', ASCENDING), ('status', ASCENDING)],
                name='idx_booking_farmer_date',
            ),
            IndexModel(
                [('centre_id', ASCENDING), ('booking_date', ASCENDING), ('status', ASCENDING)],
                name='idx_booking_centre_date',
            ),
        ],
        Collections.CROP_PRICES: [
            IndexModel(
                [('crop_name_lower', ASCENDING), ('unit_lower', ASCENDING), ('effective_from', ASCENDING)],
                unique=True,
                name='uq_crop_unit_effective',
            ),
            IndexModel([('effective_from', DESCENDING)], name='idx_crop_price_effective'),
        ],
        Collections.PROCUREMENTS: [
            IndexModel([('receipt_number', ASCENDING)], unique=True, name='uq_procurement_receipt'),
            IndexModel(
                [('booking_id', ASCENDING)],
                unique=True,
                partialFilterExpression={'booking_id': {'$type': 'objectId'}},
                name='uq_procurement_booking',
            ),
            IndexModel([('centre_id', ASCENDING), ('procurement_date', DESCENDING)], name='idx_proc_centre_date'),
            IndexModel([('farmer_id', ASCENDING), ('procurement_date', DESCENDING)], name='idx_proc_farmer_date'),
            IndexModel([('payment_status', ASCENDING), ('procurement_date', DESCENDING)], name='idx_proc_status_date'),
        ],
        Collections.PAYMENTS: [
            IndexModel(
                [('transaction_id', ASCENDING)],
                unique=True,
                partialFilterExpression={'transaction_id': {'$type': 'string'}},
                name='uq_payment_transaction_id',
            ),
            IndexModel(
                [('idempotency_key', ASCENDING)],
                unique=True,
                partialFilterExpression={'idempotency_key': {'$type': 'string'}},
                name='uq_payment_idempotency_key',
            ),
            IndexModel([('procurement_id', ASCENDING), ('payment_date', DESCENDING)], name='idx_pay_proc_date'),
            IndexModel([('farmer_id', ASCENDING), ('payment_date', DESCENDING)], name='idx_pay_farmer_date'),
            IndexModel([('centre_id', ASCENDING), ('payment_date', DESCENDING)], name='idx_pay_centre_date'),
        ],
        Collections.NOTIFICATIONS: [
            IndexModel(
                [('user_id', ASCENDING), ('is_read', ASCENDING), ('created_at', DESCENDING)],
                name='idx_notif_user_read_created',
            ),
        ],
        Collections.AUDIT_LOGS: [
            IndexModel([('resource_type', ASCENDING), ('resource_id', ASCENDING)], name='idx_audit_resource'),
            IndexModel([('action', ASCENDING), ('created_at', DESCENDING)], name='idx_audit_action_created'),
            IndexModel([('created_at', DESCENDING)], name='idx_audit_created'),
        ],
        Collections.TOKEN_BLACKLIST: [
            IndexModel([('jti', ASCENDING)], unique=True, name='uq_token_blacklist_jti'),
            IndexModel([('expires_at', ASCENDING)], expireAfterSeconds=0, name='ttl_token_blacklist_exp'),
        ],
    }

    summary = {}
    for collection_name, indexes in specs.items():
        if collection_name not in db.list_collection_names():
            db.create_collection(collection_name)
        coll = db[collection_name]
        existing = coll.index_information()
        for model in indexes:
            doc = model.document
            key_tuple = tuple(doc['key'].items())
            target_name = doc.get('name')
            for ex_name, ex_info in list(existing.items()):
                if ex_name == '_id_':
                    continue
                same_keys = tuple(ex_info['key']) == key_tuple
                same_name = ex_name == target_name
                if same_keys and not same_name:
                    coll.drop_index(ex_name)
                    existing.pop(ex_name, None)
                elif same_name and (
                    not same_keys
                    or bool(ex_info.get('unique', False)) != bool(doc.get('unique', False))
                    or ex_info.get('partialFilterExpression') != doc.get('partialFilterExpression')
                    or ex_info.get('expireAfterSeconds') != doc.get('expireAfterSeconds')
                ):
                    coll.drop_index(ex_name)
                    existing.pop(ex_name, None)
        created = coll.create_indexes(indexes)
        summary[collection_name] = len(created)
    return summary

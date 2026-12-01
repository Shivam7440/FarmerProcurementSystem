from bson import ObjectId

from core.constants import Roles
from core.mongo import Collections, col, iso_dt, parse_oid, str_id


class AnonymousMongoUser:
    id = None
    pk = None
    role = None
    email = ''
    is_active = False
    is_staff = False
    is_superuser = False

    @property
    def is_authenticated(self):
        return False

    @property
    def is_anonymous(self):
        return True

    def __str__(self):
        return 'AnonymousMongoUser'


class MongoUser:
    def __init__(self, doc, farmer_profile=None, staff_profile=None):
        self._doc = doc
        self._id = doc['_id']
        self.id = str(doc['_id'])
        self.pk = self.id
        self.full_name = doc['full_name']
        self.email = doc['email']
        self.phone = doc['phone']
        self.password = doc['password']
        self.role = doc['role']
        self.is_active = bool(doc.get('is_active', True))
        self.is_staff = bool(doc.get('is_staff', False))
        self.is_superuser = bool(doc.get('is_superuser', False))
        self.last_login = doc.get('last_login')
        self.created_at = doc.get('created_at')
        self.farmer_profile = farmer_profile
        self.staff_profile = staff_profile

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    def __str__(self):
        return f'{self.full_name} ({self.role})'


def _hydrate_users(user_docs):
    if not user_docs:
        return []

    user_ids = [u['_id'] for u in user_docs]
    farmer_map = {}
    for fp in col(Collections.FARMERS).find({'user_id': {'$in': user_ids}}):
        farmer_map[fp['user_id']] = {
            '_id': fp['_id'],
            'id': str(fp['_id']),
            'address': fp.get('address', ''),
            'village': fp.get('village', ''),
            'district': fp.get('district', ''),
            'state': fp.get('state', 'Punjab'),
        }

    staff_raw = list(col(Collections.STAFF).find({'user_id': {'$in': user_ids}}))
    all_centre_ids = []
    for sp in staff_raw:
        all_centre_ids.extend(sp.get('assigned_centre_ids', []))

    centre_map = {}
    if all_centre_ids:
        for c in col(Collections.CENTRES).find(
            {'_id': {'$in': list(set(all_centre_ids))}},
            {'code': 1, 'name': 1},
        ):
            centre_map[c['_id']] = {
                'id': str(c['_id']),
                'code': c['code'],
                'name': c['name'],
            }

    staff_map = {}
    for sp in staff_raw:
        c_ids = sp.get('assigned_centre_ids', [])
        staff_map[sp['user_id']] = {
            '_id': sp['_id'],
            'id': str(sp['_id']),
            'assigned_centre_ids': [str(cid) for cid in c_ids],
            'assigned_centres': [centre_map[cid] for cid in c_ids if cid in centre_map],
        }

    return [
        MongoUser(
            u,
            farmer_profile=farmer_map.get(u['_id']),
            staff_profile=staff_map.get(u['_id']),
        )
        for u in user_docs
    ]


def load_user_by_id(user_id):
    if not user_id:
        return None
    if isinstance(user_id, ObjectId):
        oid = user_id
    elif ObjectId.is_valid(str(user_id)):
        oid = parse_oid(user_id)
    else:
        return None
    doc = col(Collections.USERS).find_one({'_id': oid})
    if not doc:
        return None
    return _hydrate_users([doc])[0]


def serialize_mongo_user(mongo_user):
    assigned_centres = []
    if mongo_user.role == Roles.STAFF and mongo_user.staff_profile:
        assigned_centres = mongo_user.staff_profile['assigned_centres']

    farmer_profile = None
    if mongo_user.role == Roles.FARMER and mongo_user.farmer_profile:
        fp = mongo_user.farmer_profile
        farmer_profile = {
            'id': fp['id'],
            'address': fp['address'],
            'village': fp['village'],
            'district': fp['district'],
            'state': fp['state'],
        }

    return {
        'id': mongo_user.id,
        'full_name': mongo_user.full_name,
        'email': mongo_user.email,
        'phone': mongo_user.phone,
        'role': mongo_user.role,
        'is_active': mongo_user.is_active,
        'last_login': iso_dt(mongo_user.last_login),
        'created_at': iso_dt(mongo_user.created_at),
        'assigned_centres': assigned_centres,
        'farmer_profile': farmer_profile,
    }


def serialize_user_docs(user_docs):
    return [serialize_mongo_user(u) for u in _hydrate_users(user_docs)]


def user_doc_oid(user):
    if isinstance(user, MongoUser):
        return user._id
    return parse_oid(user.id if hasattr(user, 'id') else str_id(user))

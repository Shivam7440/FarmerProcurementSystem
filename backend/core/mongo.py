import re
import threading
from datetime import date, datetime, time
from datetime import timezone as dt_timezone
from decimal import Decimal

from bson import ObjectId
from bson.decimal128 import Decimal128
from django.conf import settings
from django.utils import timezone
from pymongo import MongoClient

from core.exceptions import NotFoundException, ValidationException


class Collections:
    USERS = 'users'
    FARMERS = 'farmers'
    STAFF = 'staff'
    CENTRES = 'procurement_centres'
    SLOTS = 'procurement_slots'
    QUEUE_COUNTERS = 'queue_counters'
    BOOKINGS = 'bookings'
    CROP_PRICES = 'crop_prices'
    PROCUREMENTS = 'procurements'
    PAYMENTS = 'payments'
    NOTIFICATIONS = 'notifications'
    AUDIT_LOGS = 'audit_logs'
    TOKEN_BLACKLIST = 'token_blacklist'


_lock = threading.Lock()
_client = None
_db_name_override = None


def get_client():
    global _client
    if _client is None:
        with _lock:
            if _client is None:
                _client = MongoClient(settings.MONGO_URI, tz_aware=True, tzinfo=dt_timezone.utc)
    return _client


def get_db():
    name = _db_name_override or settings.MONGO_DB_NAME
    return get_client()[name]


def col(name):
    return get_db()[name]


def set_db_name_override(name):
    global _db_name_override
    _db_name_override = name


def reset_client():
    global _client
    with _lock:
        if _client is not None:
            _client.close()
            _client = None


def now_utc():
    return timezone.now().astimezone(dt_timezone.utc)


def parse_oid(value, field_name='id', not_found_message=None):
    if isinstance(value, ObjectId):
        return value
    raw = str(value).strip() if value is not None else ''
    if not raw or not ObjectId.is_valid(raw):
        if not_found_message:
            raise NotFoundException(not_found_message)
        raise ValidationException(
            f'Invalid {field_name}.',
            errors={field_name: [f'"{value}" is not a valid identifier.']},
        )
    return ObjectId(raw)


def str_id(value):
    return str(value) if value is not None else None


def to_dec128(value):
    if value is None:
        return None
    if isinstance(value, Decimal128):
        return value
    if isinstance(value, Decimal):
        return Decimal128(value)
    return Decimal128(Decimal(str(value)))


def to_decimal(value, default='0.00'):
    if value is None:
        return Decimal(default)
    if isinstance(value, Decimal128):
        return value.to_decimal()
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def dec_str(value, default='0.00'):
    return str(to_decimal(value, default=default))


def to_date_str(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:10]


def to_time_str(value):
    if value is None:
        return None
    if isinstance(value, time):
        return value.strftime('%H:%M:%S')
    raw = str(value).strip()
    if len(raw) == 5:
        return f'{raw}:00'
    return raw


def parse_date_obj(value):
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    return date.fromisoformat(str(value)[:10])


def parse_time_obj(value):
    if isinstance(value, time):
        return value
    raw = str(value).strip()
    if len(raw) == 5:
        raw = f'{raw}:00'
    return time.fromisoformat(raw)


def iso_dt(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt_timezone.utc)
        return value.astimezone(timezone.get_current_timezone()).isoformat()
    return str(value)


def escape_regex(text):
    return re.escape(str(text).strip())

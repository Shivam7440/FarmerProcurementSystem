# Architectural Decisions (`docs/DECISIONS.md`)

## Decision 1: Local MongoDB (PyMongo) + No Docker Architecture

### Context
For local college evaluation on macOS without Docker overhead, the system runs directly against a locally installed **MongoDB Community Server** (`mongodb://localhost:27017`, database `farmer_procurement_db`) and **local Redis** (`redis://127.0.0.1:6379`).

### Evaluation & Implementation
- All PostgreSQL (`psycopg`, `dj-database-url`) and Docker (`docker-compose.yml`) configurations are removed completely.
- Django ORM is **not** used for any application data (`DATABASES = {}` in `backend/config/settings.py`; zero ORM `models.py` or `migrations/` remain).
- A centralized PyMongo connection and serialization helper layer (`backend/core/mongo.py`) provides a thread-safe `MongoClient` singleton, `ObjectId` parsing/string formatting, `Decimal128` ↔ `Decimal` helpers, and ISO datetime formatting.
- All indexes (unique, compound, partial unique, and TTL) are managed idempotently in `backend/core/indexes.py` and initialized via `python manage.py init_db`.

### MongoDB Collections (`farmer_procurement_db`)
1. `users` (unique `email`, unique `phone`)
2. `farmers` (unique `user_id`, district/village indexes)
3. `staff` (unique `user_id`, `assigned_centre_ids`)
4. `procurement_centres` (unique `code`, unique `name_lower`)
5. `procurement_slots` (unique `(centre_id, date, start_time)`)
6. `queue_counters` (atomic `$inc` sequence counters for slot tokens and procurement receipts)
7. `bookings` (unique `(slot_id, token_sequence)`, unique `(slot_id, token_number)`, partial unique active booking per `(farmer_id, slot_id)`)
8. `crop_prices` (unique `(crop_name_lower, unit_lower, effective_from)`)
9. `procurements` (unique `receipt_number`, partial unique `booking_id`)
10. `payments` (partial unique `transaction_id`, partial unique `idempotency_key`)
11. `notifications`
12. `audit_logs`
13. `token_blacklist` (unique `jti`, TTL index on `expires_at`)

---

## Decision 2: Authentication, Custom User Wrapper & PyJWT

- Password hashing uses Django's `django.contrib.auth.hashers` (`make_password` / `check_password`), requiring zero SQL auth tables.
- Requests authenticate via `ActiveJWTAuthentication` (`accounts/authentication.py`), which verifies `HS256` tokens signed with `JWT_SECRET` via `PyJWT` (`accounts/jwt_tokens.py`), loads the user from MongoDB `users`/`farmers`/`staff` into `MongoUser`, and rejects deactivated (`is_active=False`) accounts immediately.
- DRF's `UNAUTHENTICATED_USER` is set to `accounts.user.AnonymousMongoUser` so unauthenticated requests never load `django.contrib.auth.models`.
- Refresh tokens rotate on every `/api/v1/auth/refresh/` call and are invalidated atomically by inserting their `jti` into MongoDB `token_blacklist` (with TTL cleanup).

---

## Decision 3: Standalone MongoDB Concurrency & Consistency Safeguards

Standalone MongoDB Community Server does not run as a replica set, so multi-document ACID transactions are avoided in favor of single-document atomic operations (`find_one_and_update`), unique/partial indexes, and compensating rollbacks:
- **Slot Booking Capacity:** Reserves a seat atomically via `find_one_and_update` matching `{'is_active': True, '$expr': {'$lt': ['$booked_count', '$max_farmers']}}` with `{'$inc': {'booked_count': 1}}`.
- **Sequential Tokens & Receipts:** Generated atomically via `$inc` on `queue_counters`.
- **Duplicate Booking Protection:** Enforced by partial unique index `uq_active_booking_farmer_slot`; any `DuplicateKeyError` rolls back `booked_count` by `-1`.
- **`Call Next` Concurrency:** Atomically transitions a single lowest-sequence `waiting` booking to `called` via `find_one_and_update`, then verifies `in_service_count <= max_concurrent_serving` (reverting if exceeded).
- **Installment Payment Safety:** Atomically reserves payment balance via `find_one_and_update` matching `{'$expr': {'$lte': [{'$add': ['$paid_amount', amount]}, '$total_amount']}}`, inserts into `payments` (enforcing unique `transaction_id` & `idempotency_key`), and computes `payment_status` (`pending`/`partial`/`paid`) via an atomic pipeline update.

---

## Decision 4: Real-Time Channels & Local Redis

- Django Channels continues using `channels_redis.core.RedisChannelLayer` backed by local Redis (`REDIS_URL=redis://127.0.0.1:6379`).
- `JWTAuthMiddleware` (`queue_management/channels_auth.py`) authenticates WebSocket connections via `?token=` or `Sec-WebSocket-Protocol` against MongoDB `users`.
- `QueueConsumer` (`ws/v1/queue/<slot_id>/`) accepts 24-char ObjectId strings and checks farmer booking ownership or staff centre assignment before subscribing.

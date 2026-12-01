# Architecture & Viva Notes (`docs/INTERVIEW_NOTES.md`)

## 1. Why & How MongoDB (PyMongo) Is Used Without Django ORM
- All 13 application collections live in local MongoDB Community Server (`farmer_procurement_db`) accessed via a centralized PyMongo helper layer (`backend/core/mongo.py`).
- `DATABASES = {}` in `backend/config/settings.py`: there are no SQL databases (no PostgreSQL, no SQLite) and no Django ORM migrations.
- `ObjectId` values are stored natively in MongoDB for relations (`farmer_id`, `centre_id`, `slot_id`, `booking_id`, `procurement_id`) and serialized as strings in JSON API responses.
- Currency and crop quantities use MongoDB `Decimal128` mapped to Python `Decimal` to avoid floating-point rounding errors.

## 2. How Concurrency Bugs Are Prevented on Standalone MongoDB
1. **Last-Seat Overbooking:** `create_booking` atomically checks and increments capacity in one document operation (`find_one_and_update` with `$expr: {$lt: ['$booked_count', '$max_farmers']}`). Simultaneous requests competing for the last seat produce exactly one winner (`test_concurrent_last_seat_booking_allows_only_one_winner`).
2. **Atomic Sequential Tokens:** `queue_counters` uses `$inc: {'seq': 1}` so no two concurrent bookings can receive the same `token_sequence`.
3. **Double `Call Next`:** `call_next` atomically claims one `waiting` document sorted by `token_sequence` via `find_one_and_update` (`status: 'waiting' -> 'called'`), and verifies `max_concurrent_serving` (`test_concurrent_call_next_never_calls_same_farmer_twice`).
4. **Payment Overpayment & Double Submission:** `record_payment_entry` atomically increments `paid_amount` only when `$paid_amount + amount <= $total_amount`, enforces partial unique indexes on `transaction_id` and `idempotency_key`, and derives `pending`/`partial`/`paid` (`test_concurrent_duplicate_payment_rejected`).

## 3. Authentication & Real-Time Updates
- **Passwords & JWT:** PBKDF2 hashing via `django.contrib.auth.hashers`; `PyJWT` (`HS256`) issues access + refresh tokens, and refresh token rotation atomically inserts the used `jti` into MongoDB `token_blacklist` (with TTL index auto-cleanup).
- **WebSockets:** Django Channels (`Daphne` ASGI) + local Redis (`127.0.0.1:6379`) push `queue_updated`, `booking_called`, and `notification_created` events in real time after authenticating JWTs and verifying slot/centre permissions.

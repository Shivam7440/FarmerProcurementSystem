# Architectural Decisions (`docs/DECISIONS.md`)

## Decision 1: Database Migration from MongoDB (PyMongo) to PostgreSQL (Django ORM)

### Context
The original repository uses PyMongo against a standalone MongoDB instance (`mongodb://localhost:27017`) while leaving Django's `db.sqlite3` configured only for Django internals. However, the system requirements mandate:
1. **Multi-row ACID transactions with row-level locking** (`select_for_update`) for slot capacity reservation, sequential token generation, concurrent `Call Next` with per-slot active serving limits, atomic procurement + booking completion + receipt generation + audit logging, and installment payment overpayment protection.
2. **Transaction `on_commit` hooks** so Django Channels WebSocket broadcasts never fire for rolled-back transactions.
3. **Standard JWT refresh rotation and token blacklisting** via `djangorestframework-simplejwt` (`token_blacklist`), which requires Django ORM models.
4. **Complex relational aggregations** for admin analytics (daily volume, monthly trends, crop distribution, centre performance, completion rate, farmer growth), `select_related`/`prefetch_related` N+1 prevention, and `pytest-django` transactional concurrency tests.

### Evaluation of Current Setup
- Standalone MongoDB (non-replica-set) **cannot** execute multi-document ACID transactions (`Transaction numbers are only allowed on a replica set member`).
- PyMongo bypasses Django's `transaction.atomic()`, `transaction.on_commit()`, `select_for_update()`, `SimpleJWT` token blacklist, and Django ORM aggregation/migration tooling.
- Maintaining MongoDB for application data alongside Django ORM for `simplejwt` would create an inconsistent hybrid data-access layer, violating the no-hybrid rule.

### Decision
**Migrate 100% of application data, queries, indexes, constraints, and seeding to PostgreSQL 16 with Django ORM** (`psycopg[binary]`), and remove PyMongo completely.
- Provide `docker-compose.yml` at the repository root to start `postgres:16-alpine` and `redis:7-alpine` with a single command (`docker compose up -d`).
- Support `DATABASE_URL` / `DB_*` environment variables in `backend/config/settings.py`.

---

## Decision 2: Authentication, JWT & Rate Limiting

- Use a custom Django `AbstractBaseUser` (`accounts.User`) supporting login via **email or phone** (`identifier`) and role (`FARMER`, `STAFF`, `ADMIN`), with separate `FarmerProfile` and `StaffProfile` (including `assigned_centres` M2M / FK relationship).
- Use `djangorestframework-simplejwt` with `ROTATE_REFRESH_TOKENS = True`, `BLACKLIST_AFTER_ROTATION = True`, and `rest_framework_simplejwt.token_blacklist`.
- Enforce `is_active` checks on login, token refresh, REST authentication, and WebSocket JWT middleware so deactivated users are rejected immediately.
- Enforce DRF throttling (`ScopedRateThrottle`) on login and registration endpoints returning HTTP `429`.

---

## Decision 3: Domain State Machine, Tokens & Concurrency

- **Booking status state machine** enforced in `queue_management/services.py`:
  - `confirmed` -> `waiting` (check-in / window opens) or `cancelled`
  - `waiting` -> `called` (`Call Next`) or `cancelled`
  - `called` -> `serving` (`Mark Serving`) or `no_show`
  - `serving` -> `completed` (only upon procurement recording)
  - Terminal states: `completed`, `cancelled`, `no_show`.
  - Every transition validates the source state, writes an `AuditLog`, creates a `Notification` where applicable, and queues Channels broadcasts via `transaction.on_commit()`.
- **Tokens**: `Slot` tracks `next_token_seq` (locked via `select_for_update()` during booking creation) and formats tokens as `<CENTRE_CODE>-<MMDD>-<SEQ:03d>` (e.g., `LDH-0412-007`), guaranteed unique via `(slot, token_number)` DB constraint.
- **Overlapping slot & booking rules**:
  - Slot creation/update locks the `Centre` row and rejects overlapping `[start_time, end_time)` on the same `date`.
  - Booking creation locks `FarmerProfile` + `Slot` rows, checks capacity (`booked_count < max_farmers`), checks `(farmer, slot)` uniqueness, and checks for overlapping active bookings across all centres on the same date.
- **Call Next concurrency**: Locks the `Slot` row and active `Booking` rows (`select_for_update()`), enforces `active_called_or_serving < slot.max_concurrent_serving` (default 1 per assigned/active counter), claims the lowest-sequence `waiting` booking atomically, and sets `status = called`.

---

## Decision 4: Financial Precision & Installment Payments

- Use `DecimalField` exclusively for `quantity`, `price_per_unit`, `total_amount`, and `PaymentEntry.amount` (never `float`).
- Support partial/installment payments via `PaymentEntry` linked to `Procurement`.
- `Procurement` caches/computes `paid_amount` inside `transaction.atomic()` with `select_for_update()` on the `Procurement` row:
  - `paid_amount == 0` -> `pending`
  - `0 < paid_amount < total_amount` -> `partial`
  - `paid_amount >= total_amount` -> `paid`
- Reject amounts `<= 0`, overpayments (`paid_amount + amount > total_amount`), duplicate `transaction_id`, and duplicate `idempotency_key`.

---

## Decision 5: API Contract, Versioning & OpenAPI

- Mount all API endpoints under `/api/v1/` (plus `/api/schema/` and `/api/docs/` via `drf-spectacular`, and `/api/v1/health/`).
- Standardize every response via a custom `StandardJSONRenderer` and `custom_exception_handler`:
  - Success: `{ "success": true, "message": "...", "data": { ... } }`
  - Error: `{ "success": false, "message": "...", "errors": { ... } }`
  - Paginated list inside `data`: `{ "count": N, "next": ..., "previous": ..., "results": [...] }`.

---

## Decision 6: Real-time Channels & Redis

- Configure `channels_redis.core.RedisChannelLayer` backed by Redis from `REDIS_URL`.
- Authenticate WebSocket connections in `JWTAuthMiddleware` via `?token=` or `Sec-WebSocket-Protocol` subprotocol, rejecting invalid/expired/deactivated users with close code `4401`.
- Enforce authorization in consumers:
  - `QueueConsumer` (`ws/v1/queue/<slot_id>/`): farmers must hold a booking in that slot; staff must be assigned to that slot's centre; admins may subscribe to any slot.
  - `NotificationConsumer` (`ws/v1/notifications/`): users subscribe only to their own `user_notifications_<id>` group.
- Broadcast `queue_updated`, `booking_called`, and `notification_created` inside `transaction.on_commit()`.

---

## Decision 7: Frontend Architecture & Design System

- Replace Bootstrap 5 with **Tailwind CSS** configured with the reference palette tokens:
  - `forest`: `#164B37`, `forest-dark`: `#103B2C`, `lime`: `#C8F451`, `lime-soft`: `#D9F76B`, `cream`: `#F5F6EB`, `surface`: `#FFFFFF`, `ink`: `#202923`, `muted`: `#7A867D`, `border`: `#E5EBDD`.
- Replace all emojis with **Lucide React** icons.
- Use **React Hook Form** for validated forms, **Recharts** for admin analytics charts, and **Vitest + React Testing Library** for frontend unit/integration tests.

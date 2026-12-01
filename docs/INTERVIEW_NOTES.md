# Architecture & Interview Notes (`docs/INTERVIEW_NOTES.md`)

## 1. Why PostgreSQL + Django ORM Replaced Standalone MongoDB
- The original prototype stored documents in standalone MongoDB (without a replica set), which cannot perform multi-document ACID transactions, `select_for_update()` row locks, or Django `transaction.on_commit()` hooks.
- Migrating cleanly to PostgreSQL 16 + Django ORM enabled:
  - True row-level locking on `Slot`, `Booking`, and `Procurement` rows.
  - Database-enforced `CheckConstraint` (`booked_count <= max_farmers`) and partial `UniqueConstraint` (one active booking per farmer per slot).
  - Native `djangorestframework-simplejwt` token rotation and blacklisting.
  - Relational analytics (`TruncDate`, `TruncMonth`, `Coalesce`, `Sum`, `Count`) without N+1 queries.

## 2. How Concurrency Bugs Are Prevented
1. **Last-Seat Overbooking:** `create_booking` runs in `@transaction.atomic`, locks `FarmerProfile` and `Slot` with `select_for_update()`, checks `booked_count < max_farmers` and overlapping bookings across centres, and increments `booked_count` and `next_token_seq` in the same transaction. Verified with 6 simultaneous threads competing for 1 seat (`test_concurrent_last_seat_booking_allows_only_one_winner`).
2. **Double `Call Next`:** `call_next` locks the `Slot` and all active `Booking` rows (`select_for_update()`), enforces `active_called_or_serving < slot.max_concurrent_serving`, and claims the lowest `token_sequence` waiting row. Verified with simultaneous staff threads (`test_concurrent_call_next_never_calls_same_farmer_twice`).
3. **Payment Overpayment & Double Submission:** `record_payment_entry` locks the parent `Procurement` row, sums existing `PaymentEntry` rows, rejects `amount > remaining`, and enforces unique `transaction_id` and `idempotency_key` constraints. Verified under concurrent threads (`test_concurrent_duplicate_payment_rejected`).

## 3. Real-Time Updates Without Stale Reads
- All WebSocket broadcasts (`queue_updated`, `booking_called`, `notification_created`) are registered via `transaction.on_commit(...)` so clients never receive notifications for transactions that later roll back.
- WebSocket consumers authenticate JWTs in `JWTAuthMiddleware` (both query-string and `Sec-WebSocket-Protocol`) and verify slot booking ownership (farmers) or assigned centre membership (staff) before joining Channels groups.

## 4. Trade-Offs
- **Pessimistic locking (`select_for_update`) vs optimistic retries:** Row locks on individual `Slot` and `Procurement` rows keep code simple and deterministic for mandi-scale traffic without retry loops, at the cost of serializing writes on the same slot row.
- **Explicit check-in window endpoint vs Celery beat:** Check-in promotion (`confirmed -> waiting`) is triggered by the farmer or staff ("Check In All Confirmed") rather than adding a separate Celery worker, keeping local deployment to two containers (Postgres + Redis).

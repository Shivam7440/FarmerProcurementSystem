# Repository Audit (`docs/AUDIT.md`)

**Audited commit:** `da53ebf` (`Initial commit - Smart Farmer project`)  
**Audit date:** 2026-12-01  

---

## 1. Feature & Module Status Matrix

| Feature / Area | Status | File Locations | Evidence |
|---|---|---|---|
| **Backend health & DB ping** | Partial | `backend/core/views.py`, `backend/core/urls.py` | Mounted at `/api/health/` and `/api/db-health/`; tied to PyMongo `ping()`, no `/api/v1/` versioning. |
| **User registration & login (email/phone)** | Partial | `backend/accounts/services.py`, `backend/accounts/views.py`, `backend/accounts/jwt_utils.py` | Manual PyJWT + `token_blacklist` Mongo collection. No login rate limiting, no change-password endpoint, no `simplejwt` ORM blacklist. |
| **Token refresh & rotation** | Partial | `backend/accounts/services.py`, `frontend/src/services/api.js` | Rotates via MongoDB `token_blacklist` collection without atomic transaction; frontend Axios interceptor exists and queues concurrent 401s. |
| **Role-based permissions & centre scoping** | Broken / Partial | `backend/accounts/permissions.py`, `backend/accounts/admin_service.py` | `IsStaffOrAdmin` checks role only, **not** `centre_id` assignment (`admin_service.py` explicitly notes it isn't enforced). Any staff can modify any centre's queue, slots, procurement, and payments. |
| **Procurement Centres CRUD** | Partial | `backend/procurement/services.py`, `backend/procurement/views.py`, `frontend/src/pages/staff/CentreManagement.jsx` | Missing unique short `code` (needed for `LDH-0412-007` tokens) and operating hours. Staff can create/delete any centre (violates matrix: staff may only edit assigned centres, not create). |
| **Slots CRUD & overlap validation** | Partial | `backend/procurement/services.py`, `backend/procurement/repositories.py`, `frontend/src/pages/staff/SlotManagement.jsx` | Overlap check exists via query, but no DB-level lock during creation and no staff-centre assignment enforcement. |
| **Slot Booking & Token Generation** | Partial | `backend/queue_management/services.py`, `backend/queue_management/repositories.py`, `frontend/src/pages/farmer/BookSlot.jsx` | Uses Mongo `find_one_and_update` + manual compensating rollback (`booked_count: -1`), integer tokens (`#1`, `#2`) instead of `CODE-MMDD-NNN`, status starts as `BOOKED` instead of `confirmed`, blocks same-day bookings rather than overlapping time slots, and lacks cancellation cutoff enforcement. |
| **Booking State Machine** | Broken / Partial | `backend/core/constants.py`, `backend/queue_management/services.py`, `backend/procurement/services.py` | Uses `BOOKED`, `WAITING`, `CALLED`, `PROCESSING`, `COMPLETED`, `CANCELLED`. Missing `confirmed`, `serving`, `no_show`, explicit transition validator, `Mark Serving`, `No-show`, and `check-in` transitions. |
| **Queue Operations (`Call Next`, ETA)** | Partial | `backend/queue_management/services.py`, `backend/queue_management/views.py`, `frontend/src/pages/staff/QueueControl.jsx` | `QueueStatusView` has `permission_classes = [IsFarmer]` (blocks staff REST calls!). `call_next` uses `find_one_and_update` without max-concurrent-serving guard or `on_commit` broadcast. `AVERAGE_SERVICE_MINUTES = 5` is hardcoded instead of computed from 30-day history. |
| **Procurement Recording** | Partial | `backend/procurement/services.py`, `frontend/src/pages/staff/ProcurementManagement.jsx` | Uses `float` arithmetic (`round(qty * price, 2)`) instead of `Decimal`; creates `PENDING` procurement and requires separate update to complete; no walk-in support; no receipt number generation; no crop reference price table. |
| **Payments** | Partial | `backend/payments/services.py`, `frontend/src/pages/staff/PaymentManagement.jsx`, `frontend/src/pages/farmer/Payments.jsx` | Single payment record per procurement (`PENDING` -> `PROCESSING` -> `PAID`); **no installment / partial payments** (`PaymentEntry`), no derived `paid_amount`, no overpayment check, no idempotency protection. |
| **Notifications (REST + WS)** | Partial | `backend/notifications/services.py`, `backend/notifications/consumers.py`, `frontend/src/pages/farmer/Notifications.jsx` | Persists to MongoDB and pushes via Channels, but fires immediately rather than via `transaction.on_commit()`. |
| **Real-time WebSockets (Channels + Redis)** | Partial / Unverified | `backend/config/asgi.py`, `backend/queue_management/consumers.py`, `backend/queue_management/channels_auth.py` | `QueueConsumer` checks `user is None` only — **does not verify** farmer owns a booking in that slot or staff is assigned to that centre. `redis-server` is not installed/running locally, so live WS has not been verified. |
| **Farmer Dashboard & Profile** | Partial | `backend/farmers/dashboard_service.py`, `frontend/src/pages/farmer/FarmerDashboard.jsx`, `frontend/src/pages/farmer/Profile.jsx` | Works on single-booking model; missing upcoming booking card, total quantity, pending payments, dynamic 30-day ETA, and change-password UI. |
| **Staff Dashboard & Farmer Directory** | Partial | `backend/farmers/staff_dashboard_service.py`, `frontend/src/pages/staff/StaffDashboard.jsx`, `frontend/src/pages/staff/FarmerDirectory.jsx` | Not scoped to staff's assigned centres; directory searches `q` only (no district/village filter dropdowns or procurement/payment history tab). |
| **Admin Dashboard & User Management** | Partial | `backend/accounts/admin_service.py`, `frontend/src/pages/admin/AdminDashboard.jsx`, `UserManagement.jsx`, `StaffAccounts.jsx` | Reuses staff dashboard (`today` stats only); lacks total platform bookings/completed/cancelled/quantity/pending payments cards, user detail view, and centre assignment UI in StaffAccounts/Users. |
| **Admin Analytics & Charts** | Missing / Partial | `backend/farmers/reports_service.py`, `frontend/src/pages/admin/Reports.jsx` | Only basic totals + crop table + centre table. **No** daily volume, monthly trend, crop distribution, centre performance, payment status, completion rate, or farmer registration growth charts; no CSV exports. |
| **Crop Price Management** | Missing | — | No backend model/service/endpoints and no admin UI. |
| **Audit Logs** | Missing | — | No audit log table, middleware/service logging, or admin viewer. |
| **Receipts (Printable)** | Missing | — | No receipt numbers or printable receipt view/stylesheet. |
| **Search, Filter, Sort, Pagination** | Partial | Multiple `services.py` and list pages | Custom `{ items, pagination: { page, total, total_pages } }` format instead of standard `{ count, next, previous, results }`; missing sorting and several filters. |
| **OpenAPI / Swagger Docs** | Missing | — | `drf-spectacular` not installed; `/api/docs/` and `/api/schema/` do not exist. |
| **API Contract & Exception Handler** | Partial | `backend/core/responses.py`, `backend/config/expections.py` | Filename typo (`expections.py`). Returns `{ success, message }` without structured `errors: { field: [...] }` dictionary; lacks custom DRF JSON renderer. |
| **Demo Seed Command** | Placeholder / Minimal | `backend/accounts/management/commands/seed_users.py` | Only seeds 1 admin and 1 staff account. No `seed_demo_data`, no `--reset`, no relative 120-day history, no consistency check, no `DEBUG=False` guard. |
| **UI / Design System** | Mismatch | `frontend/src/index.css`, `frontend/src/components/*`, `frontend/src/pages/*` | Uses Bootstrap 5 + emoji icons + `#2e7d32` green instead of Tailwind CSS + Lucide icons + `#164B37` / `#103B2C` / `#C8F451` / `#F5F6EB` design tokens. `Sidebar.jsx` has disabled `soon` placeholder links (`/queue`, `/procurement`). |
| **Tests (Backend, Concurrency, Frontend, E2E)** | Missing | `backend/*/tests.py` | `manage.py test` ran **0 tests** across 6 empty 3-line files. No `pytest-django`, no Vitest, no concurrency tests, no Channels consumer tests. |
| **Infrastructure (`docker-compose.yml`, `.env.example`)** | Missing / Partial | `frontend/.env.example` | No `docker-compose.yml`, no `backend/.env.example`. `backend/requirements.txt` omits `daphne`; root `requirements.txt` is outdated and inconsistent with `backend/requirements.txt`. |

---

## 2. Security & Integrity Findings

1. **Missing Centre Authorization (`IDOR` / Privilege Escalation across centres):** `IsStaffOrAdmin` (`backend/accounts/permissions.py`) allows any `STAFF` user to call next, modify slots, edit centres, record procurements, and manage payments at *any* centre, ignoring `staff.centre_id`.
2. **Unauthenticated/Unscoped WebSocket Subscriptions:** `QueueConsumer.connect` (`backend/queue_management/consumers.py:39`) only checks `user is None`. Any logged-in farmer can subscribe to any slot's live queue, and any staff can subscribe to any centre's slot.
3. **Permissive `ALLOWED_HOSTS`:** `backend/config/settings.py:27` hardcodes `ALLOWED_HOSTS = ['*']`.
4. **No Login Rate Limiting:** `LoginView`, `StaffLoginView`, and `RegisterView` have `permission_classes = [AllowAny]` with zero DRF throttling (`429` never enforced).
5. **Floating-point Currency Math:** `procurement/services.py:739` computes `round(quantity * price_per_unit, 2)` with Python floats rather than `Decimal`.
6. **Non-transactional Multi-step Mutations:** Standalone MongoDB (`localhost:27017` without replica set) prevents multi-document transactions; `create_booking` relies on manual rollback, and `update_procurement` / `create_payment` / `call_next` have no rollback or `on_commit` guarantees.

---

## 3. Code Duplication & Mismatches with SRS/README

- **Duplicated Class Definition:** `backend/queue_management/repositories.py` defines `BookingRepository` twice (lines 42 and 138) and reopens it via inheritance on line 206 (`class BookingRepository(BookingRepository):`), indicating merge/append artifacts.
- **Duplicated `_ReadRepo` Helpers:** Every service module (`dashboard_service.py`, `staff_dashboard_service.py`, `reports_service.py`, `queue_management/services.py`, `payments/services.py`) redefines ad-hoc `_ReadRepo` / `_repo()` wrappers.
- **Requirements Mismatch:** Root `requirements.txt` (9 lines) differs from `backend/requirements.txt` (19 lines), and neither includes `daphne` despite `INSTALLED_APPS` requiring `'daphne'` in `settings.py:34`.
- **README Claims vs Reality:** `README.md` documents `backend/.env.example` (missing), concurrency verification tests (0 tests exist), and `Sidebar.jsx` shows "soon" badges on Farmer Live Queue and Procurement links.
- **Linter Output:** Running `oxlint` on `frontend/src` reported **21 warnings** (mostly `react/set-state-in-effect` and `react/immutability` in `useQueueSocket.js`, `useNotificationSocket.js`, `useFetch.js`, and list pages).

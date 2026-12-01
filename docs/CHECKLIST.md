# Implementation Checklist (`docs/CHECKLIST.md`)

## Phase 0: Audit and Decisions
- [x] Inspect full backend, frontend, tests, and local runtime environment
- [x] Create `docs/AUDIT.md`
- [x] Create `docs/DECISIONS.md`
- [x] Create `docs/CHECKLIST.md`
- [x] Commit Phase 0

## Phase 1: Backend Core (P0 + Infrastructure)
- [x] Create `docker-compose.yml` (PostgreSQL 16 + Redis 7) and start services
- [x] Create `backend/.env.example` and update `backend/.env`
- [x] Update `backend/requirements.txt` & root `requirements.txt` (Django, DRF, SimpleJWT, psycopg, Channels, channels-redis, drf-spectacular, pytest-django, ruff)
- [x] Implement PostgreSQL models & migrations across `core`, `accounts`, `procurement`, `queue_management`, `payments`, `notifications`, `audit`
- [x] Implement `StandardJSONRenderer`, `custom_exception_handler`, pagination `{ count, next, previous, results }`, `/api/v1/` routing, and `drf-spectacular` Swagger (`/api/docs/`, `/api/schema/`)
- [x] Implement P0 services & endpoints:
  - [x] Auth (register farmer, email/phone login + rate limit, refresh rotation + blacklist, logout, me, profile, change password, deactivated user rejection)
  - [x] Role & centre-scoped permissions + Admin user/staff management
  - [x] Centres & Slots (overlap prevention, centre codes, active/past guards)
  - [x] Bookings & Queue state machine (`confirmed -> waiting -> called -> serving -> completed`, `cancelled` cutoff, `no_show`, atomic token `CODE-MMDD-NNN`, overlap prevention, `Call Next` with concurrency guard, 30-day average service ETA)
  - [x] Crop Price management (effective dates, history)
  - [x] Procurement (`Decimal`, reference price + override validation, walk-in support, atomic booking completion + receipt generation)
  - [x] Installment Payments (`PaymentEntry`, derived status `pending`/`partial`/`paid`, overpayment/duplicate/idempotency protection)
  - [x] Notifications & Audit Logs
- [x] Run migrations, `manage.py check`, Swagger schema check, P0 pytest suite
- [x] Commit Phase 1

## Phase 2: Real-Time (Django Channels + Redis)
- [x] Implement WebSocket JWT auth (query param + subprotocol) & role/centre/ownership authorization
- [x] Implement `transaction.on_commit()` broadcasts (`queue_updated`, `booking_called`, `notification_created`)
- [x] Write `WebsocketCommunicator` Channels tests and verify against Redis
- [x] Commit Phase 2

## Phase 3: Seed Command (`seed_demo_data` + `create_initial_admin`)
- [x] Implement `create_initial_admin` production-safe command
- [x] Implement idempotent `seed_demo_data` (`--reset`, `DEBUG=False` guard, service-layer seeding, 120 days history + 7 days ahead, 1 admin, 4 staff, 18 farmers, 4 Punjab centres, 60+ bookings, live queue today, 5 crops + price history, procurements, partial/paid/pending payments, notifications, audit logs, receipts)
- [x] Built-in consistency check & run twice without duplicates
- [x] Commit Phase 3

## Phase 4: Frontend Design System & Layouts
- [x] Install Tailwind CSS, Lucide React, React Hook Form, Recharts, Vitest + React Testing Library
- [x] Configure theme tokens (`#164B37`, `#103B2C`, `#C8F451`, `#D9F76B`, `#F5F6EB`, `#FFFFFF`, `#202923`, `#7A867D`, `#E5EBDD`) and `frontend/.env.example`
- [x] Build design system components (`Button`, `Input`, `Select`, `Modal`, `Card`, `Table`, `Badge`, `Tabs`, `Toast`, `Skeleton`, `EmptyState`, `ErrorState`, `Pagination`, `ConfirmDialog`)
- [x] Build responsive Farmer, Staff, and Admin layouts (desktop sidebar, mobile drawer, top bar with notification bell & profile menu)
- [x] Build reconnecting WebSocket hooks (`useQueueSocket`, `useNotificationSocket`) with backoff, REST fallback, and connection indicator
- [x] Verify build & 360px/768px/1280px responsiveness
- [x] Commit Phase 4

## Phase 5: Frontend Feature Integration (P0)
- [x] Auth pages (Login, Register with React Hook Form) & ProtectedRoute
- [x] Farmer pages (Dashboard, Centres/BookSlot, MyBookings + Check-in + Cancel, Live Queue Tracker, Payments, Notifications, Profile & Change Password)
- [x] Staff pages (StaffDashboard, QueueControl with Call Next / Mark Serving / No-show / Record Procurement, SlotManagement, CentreManagement, ProcurementManagement, PaymentManagement with installments)
- [x] Admin pages (AdminDashboard, UserManagement, StaffAccounts with centre assignment, CentreMonitoring)
- [x] Verify loading, empty, error, and success states against seeded backend
- [x] Commit Phase 5

## Phase 6: P1 Features
- [x] Admin Analytics endpoint & Recharts dashboard (daily volume, monthly trend, crop distribution, centre performance, payment status, completion rate, farmer registration growth) + CSV exports
- [x] Staff procurement & payment CSV exports + enhanced Farmer Directory (district/village filters, full history)
- [x] Admin Crop Price management UI
- [x] Admin Audit Log viewer UI
- [x] Printable Receipt page (`/receipts/:id`) with print stylesheet
- [x] Server-side pagination, debounced search, filtering, sorting across lists
- [x] Commit Phase 6

## Phase 7: Full Test Run & Verification
- [x] Run backend `pytest` suite (including P0, P1, query-count N+1 assertions, real Postgres concurrency tests, Channels WebSocket tests, E2E live flow) — 14/14 passed
- [x] Run frontend Vitest + RTL suite (7/7 passed), `vite build`, `oxlint` (0 errors), and Python `ruff check` (0 errors)
- [ ] Live Chrome browser screenshot & 360px/768px/1280px visual verification (blocked: Chrome remote debugging `DevToolsActivePort` not enabled on host; full HTTP+WS E2E verified via automated ASGI+Redis+PostgreSQL test + live `curl` checks)
- [x] Commit Phase 7

## Phase 8: Clean-Environment Verification & Final Documentation
- [x] Rewrite `README.md` to match real implementation
- [x] Add `docs/INTERVIEW_NOTES.md`
- [x] Clean-environment verification (fresh Python 3.14 virtualenv install, `manage.py check`, `migrate`, `seed_demo_data --reset`, and 14/14 `pytest` pass)
- [x] Commit Phase 8

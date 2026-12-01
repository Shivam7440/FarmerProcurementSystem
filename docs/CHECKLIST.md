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
- [ ] Install Tailwind CSS, Lucide React, React Hook Form, Recharts, Vitest + React Testing Library
- [ ] Configure theme tokens (`#164B37`, `#103B2C`, `#C8F451`, `#D9F76B`, `#F5F6EB`, `#FFFFFF`, `#202923`, `#7A867D`, `#E5EBDD`) and `frontend/.env.example`
- [ ] Build design system components (`Button`, `Input`, `Select`, `Modal`, `Card`, `Table`, `Badge`, `Tabs`, `Toast`, `Skeleton`, `EmptyState`, `ErrorState`, `Pagination`, `ConfirmDialog`)
- [ ] Build responsive Farmer, Staff, and Admin layouts (desktop sidebar, mobile drawer, top bar with notification bell & profile menu)
- [ ] Build reconnecting WebSocket hooks (`useQueueSocket`, `useNotificationSocket`) with backoff, REST fallback, and connection indicator
- [ ] Verify build & 360px/768px/1280px responsiveness
- [ ] Commit Phase 4

## Phase 5: Frontend Feature Integration (P0)
- [ ] Auth pages (Login, Register with React Hook Form) & ProtectedRoute
- [ ] Farmer pages (Dashboard, Centres/BookSlot, MyBookings + Check-in + Cancel, Live Queue Tracker, Payments, Notifications, Profile & Change Password)
- [ ] Staff pages (StaffDashboard, QueueControl with Call Next / Mark Serving / No-show / Record Procurement, SlotManagement, CentreManagement, ProcurementManagement, PaymentManagement with installments)
- [ ] Admin pages (AdminDashboard, UserManagement, StaffAccounts with centre assignment, CentreMonitoring)
- [ ] Verify loading, empty, error, and success states against seeded backend
- [ ] Commit Phase 5

## Phase 6: P1 Features
- [ ] Admin Analytics endpoint & Recharts dashboard (daily volume, monthly trend, crop distribution, centre performance, payment status, completion rate, farmer registration growth) + CSV exports
- [ ] Staff procurement & payment CSV exports + enhanced Farmer Directory (district/village filters, full history)
- [ ] Admin Crop Price management UI
- [ ] Admin Audit Log viewer UI
- [ ] Printable Receipt page (`/receipts/:id`) with print stylesheet
- [ ] Server-side pagination, debounced search, filtering, sorting across lists
- [ ] Commit Phase 6

## Phase 7: Full Test Run & Verification
- [ ] Run backend `pytest` suite (including P0, P1, query-count N+1 assertions, real Postgres concurrency tests, Channels WebSocket tests)
- [ ] Run frontend Vitest + RTL suite & ESLint/oxlint + Python ruff
- [ ] Execute E2E browser scenario with two sessions + screenshots + responsive checks (360px, 768px, 1280px) + 0 console errors
- [ ] Commit Phase 7

## Phase 8: Clean-Environment Verification & Final Documentation
- [ ] Rewrite `README.md` to match real implementation
- [ ] Add `docs/INTERVIEW_NOTES.md`
- [ ] Clean-environment verification (fresh venv/DB check following README)
- [ ] Commit Phase 8

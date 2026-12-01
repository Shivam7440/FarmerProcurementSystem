# Smart Farmer Procurement & Queue Management System (MandiFlow)

A full-stack agricultural procurement and real-time mandi queue platform built with **Django REST Framework**, **PostgreSQL**, **Django Channels (Redis)**, and **React + Tailwind CSS**.

---

## 1. Overview & Problem Statement

Procurement centres (mandis) traditionally experience long, unscheduled waiting lines, manual token slips, opaque crop pricing/weighing records, and delayed payment visibility. This system digitizes the workflow end to end:

- Farmers book centre time slots online, receive unique sequential queue tokens (`LDH-1201-007`), check in, and monitor live queue position and estimated waiting time in real time.
- Staff operate centre-scoped live queues (`Call Next`, `Mark Serving`, `No-Show`), record crop procurement with server-verified `Decimal` totals and reference MSP prices, and log installment payments.
- Administrators oversee user accounts, staff centre assignments, crop price revisions, cross-centre analytics with CSV exports, and immutable audit logs.

---

## 2. Features by Role

### Farmer
- Registration and email/phone login with rotating JWT refresh tokens
- Active centre browsing with operating hours and live remaining slot capacity
- Atomic slot booking with sequential formatted tokens (`<CODE>-<MMDD>-<SEQ>`)
- Check-in (`confirmed -> waiting`), cancellation (up to 2 hours before slot start), and live WebSocket queue tracker with dynamic 30-day average ETA
- Procurement history, installment payment ledger, printable receipts, and real-time notifications

### Staff (Centre-Scoped)
- Operational dashboard scoped to assigned centres
- Live Queue Control (`Check In All`, `Call Next`, `Mark Serving`, `No-Show`, `Record Procurement & Complete`)
- Slot management with overlap prevention and capacity guards
- Walk-in procurement recording, installment payment entry (`pending -> partial -> paid`), and CSV exports
- Searchable Farmer Directory with district/village filters and full farmer history

### Admin
- System-wide dashboard and Recharts analytics (daily volume, monthly trends, crop distribution, centre performance, payment status, completion rate, farmer registration growth) with CSV exports
- User management (search, filter, inspect, activate/deactivate)
- Staff creation and centre assignment
- Crop price management with effective dates and immutable history
- Audit log viewer and full centre/queue oversight

---

## 3. Technology Stack

- **Backend:** Python 3.12+, Django 6.1, Django REST Framework, `djangorestframework-simplejwt` (rotation + blacklist), `drf-spectacular` (OpenAPI 3 / Swagger), Django Channels + Daphne, `channels-redis`, `psycopg[binary]`
- **Database & Broker:** PostgreSQL 16, Redis 7 (orchestrated via `docker-compose.yml`)
- **Frontend:** React 19, Vite, React Router, Tailwind CSS v4, Axios (with 401 refresh queue interceptor), React Hook Form, Lucide React, Recharts
- **Testing & Linting:** `pytest`, `pytest-django`, `pytest-asyncio`, Vitest, React Testing Library, `ruff`, `oxlint`

---

## 4. Architecture

```mermaid
flowchart LR
    React["React 19 + Tailwind + Recharts"] -->|REST /api/v1/ + Bearer JWT| DRF["Django REST Framework + Daphne ASGI"]
    React -->|WebSocket /ws/v1/ + JWT| Channels["Django Channels Consumers"]
    DRF -->|select_for_update + transaction.atomic| Postgres[("PostgreSQL 16")]
    DRF -->|transaction.on_commit| Redis[("Redis 7 Channel Layer")]
    Redis --> Channels
    Channels -->|queue_updated / booking_called / notification_created| React
```

---

## 5. Folder Structure

```text
farmer-procurement-system/
├── docker-compose.yml
├── requirements.txt
├── README.md
├── docs/
│   ├── AUDIT.md
│   ├── CHECKLIST.md
│   ├── DECISIONS.md
│   └── INTERVIEW_NOTES.md
├── backend/
│   ├── manage.py
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── .env.example
│   ├── config/              # settings, root urls (/api/v1/, /api/docs/), asgi
│   ├── core/                # AuditLog, StandardJSONRenderer, pagination, exceptions, seed_demo_data
│   ├── accounts/            # Custom User, FarmerProfile, StaffProfile, JWT, throttling, admin user mgmt
│   ├── farmers/             # Farmer dashboard, staff dashboard, farmer directory, analytics & CSV export
│   ├── procurement/         # Centres, Slots, CropPrice, Procurement, Receipt, CSV export
│   ├── queue_management/    # Booking state machine, Call Next, Channels auth & QueueConsumer
│   ├── payments/            # PaymentEntry installments, overpayment/idempotency checks, CSV export
│   ├── notifications/       # Notification model, on_commit push, NotificationConsumer
│   └── tests/               # P0, P1, concurrency, Channels WebSocket, and E2E tests
└── frontend/
    ├── package.json
    ├── vite.config.js
    ├── .env.example
    └── src/
        ├── components/      # common/ design system, layout/ (Farmer/Staff/Admin), queue/, routing/
        ├── context/         # AuthContext, ToastContext, NotificationContext
        ├── hooks/           # useQueueSocket, useNotificationSocket, useFetch, useDebounce
        ├── pages/           # auth/, farmer/, staff/, admin/, common/ (ReceiptView)
        ├── services/        # Axios client + domain API modules (/api/v1/)
        └── test/            # Vitest + React Testing Library suite
```

---

## 6. Setup & Running Locally

### Step 1: Start PostgreSQL & Redis
```bash
docker compose up -d
```
Default ports: PostgreSQL on `127.0.0.1:5433` (`farmer_procurement_db`, user `fps_user`, password `fps_password`) and Redis on `127.0.0.1:6379`.

### Step 2: Backend Setup
```bash
cd backend
python3 -m venv venv   # requires Python 3.12+ (e.g. python3.14 -m venv venv)
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo_data
```
For production admin setup without demo data:
```bash
python manage.py create_initial_admin --email admin@example.com --phone 9000000001 --password StrongPassword123
```

### Step 3: Run Backend (HTTP + WebSockets)
```bash
cd backend
source venv/bin/activate
python manage.py runserver 127.0.0.1:8000
```
- API base: `http://127.0.0.1:8000/api/v1/`
- Swagger UI: `http://127.0.0.1:8000/api/docs/`
- OpenAPI Schema: `http://127.0.0.1:8000/api/schema/`

### Step 4: Frontend Setup & Run
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
- Frontend UI: `http://127.0.0.1:5173/`

---

## 7. Environment Variables

### `backend/.env`
- `DEBUG` (`True` for local dev; `seed_demo_data` refuses to run when `False` unless `--force`)
- `SECRET_KEY`, `ALLOWED_HOSTS`
- `DATABASE_URL` (e.g. `postgresql://fps_user:fps_password@127.0.0.1:5433/farmer_procurement_db`)
- `REDIS_URL` (`redis://127.0.0.1:6379/0`)
- `JWT_ACCESS_TOKEN_MINUTES`, `JWT_REFRESH_TOKEN_DAYS`
- `CORS_ALLOWED_ORIGINS`
- `BOOKING_CANCEL_CUTOFF_HOURS`, `NO_SHOW_GRACE_MINUTES`, `DEFAULT_AVG_SERVICE_MINUTES`, `MAX_CONCURRENT_SERVING_PER_SLOT`

### `frontend/.env`
- `VITE_API_URL=http://127.0.0.1:8000/api/v1`
- `VITE_WS_URL=ws://127.0.0.1:8000/ws/v1`

---

## 8. Demo Credentials (from `python manage.py seed_demo_data`)

| Role | Email | Password | Scope |
|---|---|---|---|
| Admin | `admin@procurement.in` | `Admin@123` | All centres, analytics, users, prices, audit logs |
| Staff (Ludhiana) | `staff.ludhiana@procurement.in` | `Staff@123` | Ludhiana Grain Mandi (`LDH`) |
| Staff (Jalandhar) | `staff.jalandhar@procurement.in` | `Staff@123` | Jalandhar Krishi Kendra (`JLD`) |
| Staff (Amritsar) | `staff.amritsar@procurement.in` | `Staff@123` | Amritsar Bhagtanwala Mandi (`ASR`) |
| Staff (Patiala) | `staff.patiala@procurement.in` | `Staff@123` | Patiala Anaj Mandi (`PTL`) |
| Farmer | `gurpreet@farmer.in` | `Farmer@123` | Farmer portal (18 farmers seeded) |

Reset and re-seed cleanly at any time:
```bash
python manage.py seed_demo_data --reset
```

---

## 9. Testing & Linting Commands

### Backend
```bash
cd backend
source venv/bin/activate
pytest -v
ruff check .
```

### Frontend
```bash
cd frontend
npm test
npm run build
npm run lint
```

---

## 10. Key Design Decisions & Known Limitations

- **Booking State Machine:** `confirmed -> waiting -> called -> serving -> completed` (plus `cancelled` and `no_show` terminal branches). Every transition validates allowed source states and records an `AuditLog`.
- **Concurrency Strategy:** Booking capacity reservation (`Slot`), token sequence increment, `Call Next` active-counter limits, and installment payment balance verification all run inside `transaction.atomic()` with PostgreSQL `select_for_update()` row locks and DB check/unique constraints. WebSocket broadcasts fire inside `transaction.on_commit()`.
- **Payments Model:** Record-keeping only (installment `PaymentEntry` rows summed into `Procurement.paid_amount` with derived `pending`/`partial`/`paid` status). No live payment gateway is integrated.
- **Known Limitations:** SMS/email alerts are not wired externally (in-app + WebSocket notifications only); no automatic background scheduler transitions `confirmed` to `waiting` or `called` to `no_show` without staff/farmer action or calling the check-in window endpoint.

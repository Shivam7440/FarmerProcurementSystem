# Smart Farmer Procurement & Queue Management System (MandiFlow)

A full-stack agricultural procurement and real-time mandi queue platform built with **Django REST Framework**, **MongoDB (PyMongo)**, **Django Channels (Redis)**, and **React + Tailwind CSS**.

---

## 1. Overview & Problem Statement

Procurement centres (mandis) traditionally experience long, unscheduled waiting lines, manual token slips, opaque crop pricing/weighing records, and delayed payment visibility. This system digitizes the workflow end to end:

- Farmers book centre time slots online, receive unique sequential queue tokens (`LDH-1201-007`), check in, and monitor live queue position and estimated waiting time in real time.
- Staff operate centre-scoped live queues (`Call Next`, `Mark Serving`, `No-Show`), record crop procurement with server-verified `Decimal` / `Decimal128` totals and reference MSP prices, and log installment payments.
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

- **Backend:** Python 3.12+, Django 6.1, Django REST Framework, `PyJWT` (access + single-use rotating refresh tokens with MongoDB `token_blacklist`), `drf-spectacular` (OpenAPI 3 / Swagger), Django Channels + Daphne, `channels-redis`, `pymongo`
- **Database & Broker:** Local **MongoDB Community Server** (`farmer_procurement_db`, no ORM/SQL database), Local **Redis** (`127.0.0.1:6379` channel layer)
- **Frontend:** React 19, Vite, React Router, Tailwind CSS v4, Axios (with 401 refresh queue interceptor), React Hook Form, Lucide React, Recharts
- **Testing & Linting:** `pytest`, `pytest-asyncio`, Vitest, React Testing Library, `ruff`, `oxlint`

> **No SQL Database / No Docker:** Application data, users, profiles, tokens, queue counters, analytics, and audit logs live 100% in MongoDB via PyMongo (`DATABASES = {}` in Django `settings.py`).

---

## 4. Architecture & MongoDB Collections

```mermaid
flowchart LR
    React["React 19 + Tailwind + Recharts"] -->|REST /api/v1/ + Bearer JWT| DRF["Django REST Framework + Daphne ASGI"]
    React -->|WebSocket /ws/v1/ + JWT| Channels["Django Channels Consumers"]
    DRF -->|Atomic find_one_and_update + Indexes| Mongo[("Local MongoDB Community Server")]
    DRF -->|Channel group_send| Redis[("Local Redis Broker")]
    Redis --> Channels
    Channels -->|queue_updated / booking_called / notification_created| React
```

**MongoDB Collections (`farmer_procurement_db`):**
`users`, `farmers`, `staff`, `procurement_centres`, `procurement_slots`, `queue_counters`, `bookings`, `crop_prices`, `procurements`, `payments`, `notifications`, `audit_logs`, `token_blacklist`.

---

## 5. Folder Structure

```text
farmer-procurement-system/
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
│   ├── config/              # settings (MongoDB + Redis + JWT), root urls (/api/v1/, /api/docs/), asgi
│   ├── core/                # MongoClient singleton (mongo.py), indexes.py, init_db, seed_demo_data, AuditLog
│   ├── accounts/            # MongoUser, PyJWT rotation/blacklist, PBKDF2 hashing, centre permissions
│   ├── farmers/             # Farmer dashboard, staff dashboard, farmer directory, analytics & CSV export
│   ├── procurement/         # Centres, Slots, CropPrice, Procurement (Decimal128), Receipt, CSV export
│   ├── queue_management/    # Atomic booking/queue state machine, QueueConsumer, Channels JWT middleware
│   ├── payments/            # PaymentEntry installments, atomic balance guard, idempotency, CSV export
│   ├── notifications/       # Notification persistence & NotificationConsumer WebSocket push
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

## 6. macOS Local Setup & Running Instructions (No Docker)

### Prerequisites on macOS
1. **Install Python 3.12+:** Download from https://www.python.org/downloads/ or run `brew install python`.
2. **Install Node.js and npm:** Download LTS from https://nodejs.org/ or run `brew install node`.
3. **Install MongoDB Community Server:**
   ```bash
   brew tap mongodb/brew
   brew install mongodb-community@7.0 mongosh
   ```
4. **Install Redis:**
   ```bash
   brew install redis
   ```
   *(Note: `redis-server` and `redis-cli` are also bundled in `backend/venv/bin` if Homebrew bottles are unavailable on Intel Macs.)*

### Step 1: Start Local MongoDB & Redis
```bash
# Start MongoDB Community Server on mongodb://localhost:27017
brew services start mongodb-community@7.0
mongosh --eval "db.runCommand({ ping: 1 })"

# Start Redis on redis://127.0.0.1:6379
brew services start redis
redis-cli ping
```
*(If using the `redis-server` inside `backend/venv`, run `./venv/bin/redis-server --port 6379` in its own terminal after activating `venv`.)*

### Step 2: Backend Setup
```bash
cd backend
python3 -m venv venv   # requires Python 3.12+
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Step 3: Initialize MongoDB & Seed Demo Data
```bash
cd backend
source venv/bin/activate
python manage.py init_db
python manage.py seed_demo_data
```
For production admin setup without demo data:
```bash
python manage.py create_initial_admin --email admin@example.com --phone 9000000001 --password StrongPassword123
```

### Step 4: Run Django & React (Two Separate Terminals)
Django (API + WebSockets) and React (Vite UI) run in **separate terminals**:

**Terminal 1 — Django ASGI Server:**
```bash
cd backend
source venv/bin/activate
python manage.py runserver 127.0.0.1:8000
```
- API base: `http://127.0.0.1:8000/api/v1/`
- DB Health (`MongoDB ping`): `http://127.0.0.1:8000/api/v1/db-health/`
- Swagger UI: `http://127.0.0.1:8000/api/docs/`
- OpenAPI Schema: `http://127.0.0.1:8000/api/schema/`

**Terminal 2 — React Vite Dev Server:**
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
- `SECRET_KEY`, `JWT_SECRET`, `ALLOWED_HOSTS`
- `MONGO_URI` (default `mongodb://localhost:27017`)
- `MONGO_DB_NAME` (default `farmer_procurement_db`)
- `REDIS_URL` (default `redis://127.0.0.1:6379`)
- `JWT_ACCESS_TOKEN_MINUTES`, `JWT_REFRESH_TOKEN_DAYS`
- `CORS_ALLOWED_ORIGINS` (`http://localhost:5173,http://127.0.0.1:5173`)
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

Make sure local MongoDB (`27017`) and local Redis (`6379`) are running before executing backend tests.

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

- **Pure MongoDB Data Layer (`DATABASES = {}`):** All 13 collections are accessed through PyMongo in `core/mongo.py` with indexes initialized by `core/indexes.py` (`python manage.py init_db`). ObjectIds are serialized as strings in JSON responses.
- **Concurrency on Standalone MongoDB:** Uses atomic `find_one_and_update` with `$expr` guards (`booked_count < max_farmers`, `paid_amount + amount <= total_amount`), `queue_counters` `$inc` sequences, partial unique indexes, and compensating rollbacks where multi-document operations are required without a replica set.
- **Passwords & JWT:** Passwords use Django's PBKDF2 hashers (`make_password` / `check_password`); JWTs use `PyJWT` signed with `JWT_SECRET` and single-use refresh token rotation stored in MongoDB `token_blacklist` (with TTL expiry).
- **Payments Model:** Record-keeping only (installment `payments` documents summed into `procurements.paid_amount` with derived `pending`/`partial`/`paid` status). No external payment gateway is wired.

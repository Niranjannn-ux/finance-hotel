# HotelFinance — Multi-Business Hotel Financial Management System

A modular, multi-tenant **Hotel Financial Management System** ("one software, multiple businesses") built with **Django 5.2**, **Django REST Framework**, **PostgreSQL 16**, **JWT Authentication**, **Bootstrap 5**, and **58mm ESC/POS Thermal Receipt Printing**.

Designed for hotels, restaurants, cafes, and hospitality outlets across **mobile phones, tablets, and desktop monitors**, with strict `Decimal` financial accuracy, complete per-business data isolation, customizable business branding & logos, soft-cancellation safety, and immutable audit trails.

---

## Technology Stack

| Layer | Technology | Role in This System |
|---|---|---|
| **Language** | Python 3.12+ | Core backend runtime and strict `Decimal` monetary arithmetic (zero floating-point math) |
| **Backend Framework** | Django 5.2 LTS | Modular domain apps, ORM, migrations, admin, and template routing |
| **REST API** | Django REST Framework 3.16 | Versioned `/api/v1/` endpoints, serializers, pagination, filtering, and validation |
| **Authentication** | SimpleJWT (`token_blacklist`) | Stateless JWT access/refresh tokens with refresh-token blacklisting on logout and `ADMIN`/`STAFF` roles |
| **Database** | PostgreSQL 16 (`psycopg` 3) | Normalized relational schema with `DecimalField`, check constraints, and case-insensitive unique indexes |
| **API Documentation** | `drf-spectacular` | Auto-generated OpenAPI 3 schema with interactive Swagger UI (`/api/docs/`) and ReDoc (`/api/redoc/`) |
| **Frontend UI** | Bootstrap 5, HTML5, CSS3, Modular JS | Responsive mobile-first & large-screen interface with bottom quick-nav, slide-out drawer, and Chart.js dashboards |
| **Thermal Printing** | `python-escpos` & `pyserial` | 58mm (32-char) compact receipt formatting, Preview/Test mode, Network/USB/Serial Bluetooth, and Android RawBT ESC/POS |
| **Report Exports & Sharing** | ReportLab & Pillow | Vector A4 PDF download, high-resolution PNG report image, and WhatsApp text/file sharing |
| **Production Serving** | Gunicorn & WhiteNoise | Multi-worker WSGI server and compressed static asset delivery |
| **Testing & CI** | `pytest`, `pytest-django`, GitHub Actions | Automated PostgreSQL test suite verifying financial math, permissions, audit logs, APIs, and 58mm formatting |

---

## Core Business Capabilities

- **Public Landing Page & Self-Service Business Onboarding (`apps/web`, `apps/accounts`)**: Neutral public About & Vision landing page (`/`), Login (`/login/`), and Sign Up (`/signup/`) where any hotel or hospitality business can create its own isolated workspace, owner `ADMIN` account, and starter categories in seconds.
- **Multi-Business Tenant Isolation & Custom Branding (`apps/accounts`)**: Every business has strictly isolated users, categories, cash/online transactions, daily reports, snapshots, printer settings, and audit logs. Admins can customize their business name, address, phone, and upload a custom logo (`PATCH /api/v1/accounts/business/`), dynamically updating the workspace UI, favicon, PDF/PNG exports, WhatsApp summaries, and 58mm receipts.
- **Role-Based Access & Audit Trail (`apps/accounts`, `apps/audit_logs`)**: Separate `ADMIN` and `STAFF` roles per business, soft-cancellation instead of hard deletion, `transaction.atomic()` writes, `client_request_id` idempotency keys, and full before/after JSON snapshots.
- **Cash Management (`apps/cash_management`)**: Daily cash expense recording with reusable categories (pick existing or create inline), inline edit modal (name, amount, note) with audit history, and manually entered physical cash balance remaining.
- **Online Payments (`apps/online_payments`)**: Official **Online Payments** tracking for online expenses, online income (reusable income sources), inline edit & soft-cancellation, gross transaction volume, net movement, and explicit opening/closing balance continuity.
- **Daily & Historical Financial Reports (`apps/daily_reports`)**: Single-source-of-truth daily consolidation, bulk-query date-range history (zero N+1 queries), finalized daily snapshots with live-DB staleness detection, and one-click **PDF**, **PNG Image**, and **WhatsApp** export/sharing.
- **Live Analytics Dashboard (`apps/dashboard`)**: Today's KPIs, 14-day business vs. expense chart, monthly summary, and category breakdowns powered by REST APIs.
- **58mm Thermal Receipt Printing (`apps/thermal_printing`)**: Live 58mm paper preview, test-print mode without hardware, configurable Network/USB/Serial Bluetooth/File drivers, and one-tap Android RawBT printing.

---

## Canonical Financial Formulas

All calculations run exclusively in backend Python `Decimal` services (`ROUND_HALF_UP`, 2 decimal places) — never duplicated in views or frontend JavaScript:

| Section | Formula |
|---|---|
| **Cash Management** | `Total Cash = Total Cash Expense + Physical Cash Balance` |
| **Online Payments** | `Total Online Payment Income = Total Online Expense + Total Online Income` *(gross transaction volume)* |
| **Online Payments** | `Online Net Movement = Total Online Income - Total Online Expense` |
| **Online Payments** | `Online Closing Balance = Online Opening Balance + Online Net Movement` |
| **Final Summary** | `Total Business = Total Cash + Total Online Income` |
| **Final Summary** | `Total Expense = Total Cash Expense + Total Online Expense` |
| **Final Summary** | `Total Balance = Total Business - Total Expense` |

> **Important**: Gross online transaction volume (`Total Online Payment Income`) is always kept distinct from actual available balances (`Physical Cash Balance`, `Online Closing Balance`, and `Total Balance`). Date-range reports sum flow metrics across days and report point-in-time closing balances from the latest active date.

---

## Project Architecture

```text
hotel-finance/
├── config/
│   ├── settings/           # base.py, development.py, production.py
│   ├── urls.py             # Versioned /api/v1/*, Swagger/ReDoc, web routes
│   ├── asgi.py & wsgi.py
├── apps/
│   ├── core/               # Base models, Decimal validators, seed_categories cmd
│   ├── accounts/           # Business tenant model, Custom User (ADMIN/STAFF), JWT auth, permissions
│   ├── audit_logs/         # Per-business immutable financial & auth audit log trail
│   ├── expense_categories/ # Per-business case-insensitive reusable expense categories
│   ├── income_categories/  # Per-business case-insensitive reusable online income sources
│   ├── cash_management/    # Per-business cash expenses & manual physical cash balance
│   ├── online_payments/    # Per-business online expenses, online income, explicit opening balance
│   ├── daily_reports/      # Per-business consolidated daily/range reports, snapshots & PDF/PNG/WhatsApp exports
│   ├── dashboard/          # Per-business KPI & chart aggregation services
│   ├── thermal_printing/   # Per-business 58mm ESC/POS receipt formatter & printer drivers
│   └── web/                # Public landing page + modular Bootstrap 5 app templates
├── templates/              # Public landing/auth pages + base shell & 11 responsive app pages
├── static/                 # Responsive CSS + modular page JS controllers
├── tests/                  # Financial, API integration, review, and route tests
├── docs/ARCHITECTURE.md    # Detailed architectural design document
├── scripts/setup_db.sh     # PostgreSQL role & database bootstrap script
├── .github/                # CI workflow & Pull Request template
├── CONTRIBUTING.md         # Team collaboration & branching guide
├── .env.example            # Environment variable template
├── requirements.txt
└── manage.py
```

---

## Local Setup (For Teammates)

### 1. Clone & Create Virtual Environment

```bash
git clone https://github.com/Niranjannn-ux/finance-hotel.git
cd finance-hotel
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables

```bash
cp .env.example .env
```

Update `.env` with your local PostgreSQL credentials and hotel details if needed. **Never commit `.env`.**

### 3. Initialize PostgreSQL 16 Database

Ensure PostgreSQL 16+ is running (macOS Homebrew: `brew services start postgresql@16`), then run:

```bash
bash scripts/setup_db.sh
```

### 4. Run Migrations, Seed Categories & Create Admin

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_categories        # Optional: reusable category names only (no fake transactions)
python manage.py collectstatic --noinput
```

### 5. Start the Server

- **Local machine only**:
  ```bash
  python manage.py runserver
  ```
- **Accessible from phones on the same Wi-Fi** *(add your machine's LAN IP to `ALLOWED_HOSTS` in `.env`)*:
  ```bash
  python manage.py runserver 0.0.0.0:8000
  ```

Open:
- **Public Landing Page**: `http://127.0.0.1:8000/`
- **Login / Sign Up**: `http://127.0.0.1:8000/login/` and `http://127.0.0.1:8000/signup/`
- **Dashboard (after sign-in)**: `http://127.0.0.1:8000/dashboard/`
- **Swagger UI**: `http://127.0.0.1:8000/api/docs/`
- **ReDoc**: `http://127.0.0.1:8000/api/redoc/`
- **Django Admin**: `http://127.0.0.1:8000/admin/`

---

## REST API Modules

| Module | Base Endpoint |
|---|---|
| Accounts & JWT Auth | `/api/v1/accounts/` |
| Expense Categories | `/api/v1/expense-categories/` |
| Income Sources | `/api/v1/income-categories/` |
| Cash Management | `/api/v1/cash/` |
| Online Payments | `/api/v1/online-payments/` |
| Daily & Historical Reports | `/api/v1/daily-reports/` |
| Dashboard Analytics | `/api/v1/dashboard/` |
| 58mm Thermal Printing | `/api/v1/printing/` |
| Audit Logs *(Admin only)* | `/api/v1/audit-logs/` |

---

## Testing & Verification

Run the automated test suite and schema checks before opening a Pull Request:

```bash
pytest
python manage.py check --database default
python manage.py makemigrations --check --dry-run
python manage.py spectacular --file /tmp/schema.yml
```

---

## Team Collaboration

See [CONTRIBUTING.md](CONTRIBUTING.md) for our branching workflow (`main`, `feature/*`, `fix/*`), financial code standards, migration guidelines, and Pull Request checklist. Automated checks run via GitHub Actions on every push and PR.

# Hotel Financial Management System

A modular, production-grade **Hotel Financial Management System** built with **Django 5.2**, **Django REST Framework**, **PostgreSQL**, **SimpleJWT**, **OpenAPI/Swagger (`drf-spectacular`)**, **Bootstrap 5**, and **58mm ESC/POS thermal receipt printing (`python-escpos`)**.

## Key Features

- **Role-Based Authentication & Security**: Custom `User` model (`ADMIN` and `STAFF` roles), JWT access/refresh tokens with refresh-token blacklisting on logout, and strict permission enforcement.
- **Cash Management (`apps/cash_management`)**: Daily cash expense recording with reusable expense categories (select existing or create inline), manual physical cash balance entry, and exact `Decimal` calculation (`Total Cash = Total Cash Expense + Physical Cash Balance`).
- **Online Payments (`apps/online_payments`)**: Dedicated **Online Payments** tracking with online expenses, online income (reusable income sources), gross online transaction volume (`Total Online Payment Income`), net movement, explicit opening online balance (with carry-forward helper and explicit zero-assumption warning), and actual `Online Closing Balance`.
- **Consolidated Daily & Historical Reports (`apps/daily_reports`)**: Single-source-of-truth daily report combining Cash Management and Online Payments into `Total Business`, `Total Expense`, and `Total Balance`, plus date-range historical reports and finalized daily snapshots.
- **Live Financial Dashboard (`apps/dashboard`)**: Today's KPIs, 14-day business/expense chart, monthly summary, and category breakdowns powered by REST APIs and Chart.js.
- **58mm Thermal Receipt Printing (`apps/thermal_printing`)**: Compact 32-column 58mm receipt layout, Indian Rupee formatting, live HTML paper preview, safe Preview/Test print mode (works with no printer attached), and configurable ESC/POS hardware drivers (Network TCP/IP, USB, Serial, System File).
- **Financial Safety & Audit Trail (`apps/audit_logs`)**: Soft-cancellation instead of permanent deletion, `transaction.atomic()` writes, `client_request_id` duplicate-submission protection, unique daily balance/snapshot constraints, and full before/after audit logging.

---

## Project Structure

```text
hotel-finance/
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── development.py
│   │   └── production.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── apps/
│   ├── core/
│   ├── accounts/
│   ├── audit_logs/
│   ├── expense_categories/
│   ├── income_categories/
│   ├── cash_management/
│   ├── online_payments/
│   ├── daily_reports/
│   ├── dashboard/
│   ├── thermal_printing/
│   └── web/
├── templates/
├── static/
├── media/
├── tests/
├── docs/ARCHITECTURE.md
├── scripts/setup_db.sh
├── .env.example
├── pytest.ini
├── requirements.txt
└── manage.py
```

---

## Setup & Installation

### 1. Activate Virtual Environment & Install Dependencies

```bash
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and adjust credentials if needed:

```bash
cp .env.example .env
```

### 3. Setup PostgreSQL Database

Ensure PostgreSQL 16+ is running (on macOS with Homebrew: `brew services start postgresql@16`), then initialize the database and role:

```bash
bash scripts/setup_db.sh
```

### 4. Run Database Migrations

```bash
python manage.py migrate
```

### 5. Create an Admin Account

```bash
python manage.py createsuperuser
```

*(Optional)* Seed standard reusable expense categories and online income source names (creates no financial transactions):

```bash
python manage.py seed_categories
```

### 6. Collect Static Files (optional for development, required for production)

```bash
python manage.py collectstatic --noinput
```

---

## Running the Application

```bash
python manage.py runserver
```

- **Web Interface**: http://127.0.0.1:8000/ (redirects unauthenticated users to `/login/`)
- **Swagger UI (OpenAPI Docs)**: http://127.0.0.1:8000/api/docs/
- **ReDoc**: http://127.0.0.1:8000/api/redoc/
- **Django Admin**: http://127.0.0.1:8000/admin/

---

## REST API Overview

| Module | Base URL |
|---|---|
| Accounts & JWT Auth | `/api/v1/accounts/` |
| Expense Categories | `/api/v1/expense-categories/` |
| Income Sources | `/api/v1/income-categories/` |
| Cash Management | `/api/v1/cash/` |
| Online Payments | `/api/v1/online-payments/` |
| Daily & Range Reports | `/api/v1/daily-reports/` |
| Dashboard Analytics | `/api/v1/dashboard/` |
| 58mm Thermal Printing | `/api/v1/printing/` |
| Audit Logs (Admin only) | `/api/v1/audit-logs/` |

---

## Running Automated Tests

Tests run against a dedicated PostgreSQL test database using `pytest`:

```bash
pytest
```

You can also validate the Django configuration and OpenAPI schema:

```bash
python manage.py check --database default
python manage.py spectacular --file /tmp/schema.yml
```

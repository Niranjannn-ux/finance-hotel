# Hotel Financial Management System — Architecture

## Modular Django Application Layout

Every business domain lives in its own Django application under `apps/`:

- **`apps.core`**: Shared abstract base models (`TimeStampedModel`, `AuditTrackedModel`, `CancellableFinancialModel`), strict `Decimal` financial validators (rejecting floats, zero/negative transaction amounts, and negative balances), standard DRF pagination, and JSON-safe audit serialization helpers.
- **`apps.accounts`**: Custom `User` model (`ADMIN` / `STAFF` roles), SimpleJWT login/refresh/logout (with refresh token blacklisting), role-based DRF permission classes (`IsAdminRole`, `IsStaffOrAdmin`, `IsAdminOrReadOnly`), and user CRUD services.
- **`apps.audit_logs`**: Immutable `AuditLog` model and `record_audit_log()` service recording actor, action, timestamp, IP address, reason, and before/after JSON snapshots for financial mutations, auth events, and print jobs.
- **`apps.expense_categories`**: Reusable `ExpenseCategory` master table with PostgreSQL case-insensitive unique constraint (`Lower("name")`), usage scope (`CASH`, `ONLINE`, `BOTH`), and automatic reuse/promotion.
- **`apps.income_categories`**: Reusable `IncomeCategory` master table with PostgreSQL case-insensitive unique constraint (`Lower("name")`).
- **`apps.cash_management`**: `CashExpense` (soft-cancellable, idempotency key, DB check `amount > 0`) and `DailyCashBalance` (unique per date, manually entered physical cash remaining). Authoritative service: `calculate_daily_cash_summary(target_date)`.
- **`apps.online_payments`**: Official account name **Online Payments**. `OnlineExpense`, `OnlineIncome` (both soft-cancellable, positive amounts), and `DailyOnlineBalance` (explicit opening balance unique per date). Authoritative service: `calculate_daily_online_summary(target_date)`.
- **`apps.daily_reports`**: `DailyReportSnapshot` (unique per date) and consolidated services (`generate_daily_report`, `generate_date_range_report`) that delegate strictly to `cash_management.services` and `online_payments.services` with zero duplicated calculation logic.
- **`apps.dashboard`**: Aggregation service (`get_dashboard_overview`, `get_monthly_summary`, `get_expense_breakdown`, `get_income_breakdown`) powering dashboard KPIs and Chart.js visualizations via REST APIs.
- **`apps.thermal_printing`**: `PrinterConfiguration` (Preview/Test, Network TCP/IP, USB, Serial, File), `PrintJob` audit history, pure 58mm (32-char) receipt formatter (`receipt_formatter.py`), and `python-escpos` payload builder (`services.py`).
- **`apps.web`**: Thin Django template views serving the 11 modular Bootstrap 5 pages; all data operations flow through `/api/v1/...` using modular JS files in `static/js/`.

## Canonical Financial Definitions (Single Source of Truth)

All calculations use Python `Decimal` quantized to `0.01` (`ROUND_HALF_UP`).

### Cash Management
- **Total Cash Expense** = $\sum$ active `CashExpense.amount` for date
- **Physical Cash Balance** = manually entered `DailyCashBalance.physical_cash_balance`
- **Total Cash** = `Total Cash Expense + Physical Cash Balance`

### Online Payments
- **Total Online Expense** = $\sum$ active `OnlineExpense.amount` for date
- **Total Online Income** = $\sum$ active `OnlineIncome.amount` for date
- **Total Online Payment Income** = `Total Online Expense + Total Online Income` *(gross online transaction-volume metric; explicitly separated from closing account balance)*
- **Online Net Movement** = `Total Online Income - Total Online Expense`
- **Online Opening Balance** = explicitly entered `DailyOnlineBalance.opening_balance` *(if omitted, explicitly flagged as assumed `0.00`)*
- **Online Closing Balance** = `Online Opening Balance + Total Online Income - Total Online Expense`

### Final Financial Summary
- **Total Business** = `Total Cash + Total Online Payment Income`
- **Total Expense** = `Total Cash Expense + Total Online Expense`
- **Total Balance** = `Physical Cash Balance + Online Closing Balance`

For multi-day date ranges, flow figures (`Total Business`, `Total Expense`, `Online Income`, etc.) are summed across days while point-in-time balances (`Physical Cash Balance`, `Online Closing Balance`, `Total Balance`) are reported as of the latest active day in the range.

# Contributing & Team Workflow Guide

Welcome to the **Hotel Financial Management System** repository. Follow these standards so the team can ship reliably without breaking financial calculations or database migrations.

---

## 1. Branching Strategy

- **`main`**: Always deployable and passing CI. Do not push untested commits directly to `main`.
- **Feature branches**: `feature/<short-description>` (e.g. `feature/monthly-pdf-export`)
- **Bug fixes**: `fix/<short-description>` (e.g. `fix/online-balance-filter`)
- **Chores / Docs**: `chore/<short-description>` or `docs/<short-description>`

### Standard Workflow

```bash
git checkout main
git pull origin main
git checkout -b feature/your-task

# Make changes, run tests locally
pytest
python manage.py makemigrations --check --dry-run

git add .
git commit -m "feat(reports): add concise description"
git push -u origin feature/your-task
```

Then open a Pull Request into `main` on GitHub and complete the PR checklist.

---

## 2. Engineering & Financial Safety Rules

1. **Never use `float` for money** — always use `Decimal` and `DecimalField(max_digits=12, decimal_places=2)` with helpers in `apps/core/validators.py`.
2. **Single source of truth for calculations** — keep financial formulas inside dedicated `services.py` modules (`cash_management/services.py`, `online_payments/services.py`, `daily_reports/services.py`). Never duplicate financial math in views or frontend JavaScript.
3. **Never change agreed financial formulas silently** — any formula adjustment requires team/owner sign-off and corresponding test updates.
4. **Preserve auditability** — wrap financial mutations in `@transaction.atomic`, use soft-cancellation (`cancel()`) instead of hard-deleting monetary records, and call `record_audit_log(...)`.
5. **Keep apps modular** — each business domain belongs in its own Django app under `apps/` with its own `models.py`, `services.py`, `serializers.py`, `views.py`, and `urls.py`.
6. **Never commit secrets or local artifacts** — `.env`, `venv/`, `staticfiles/`, and local DB dumps must remain ignored. When adding a new env variable, document it in `.env.example`.

---

## 3. Pre-PR Verification Checklist

Run these commands locally before pushing:

```bash
source venv/bin/activate
pytest
python manage.py check --database default
python manage.py makemigrations --check --dry-run
python manage.py spectacular --file /tmp/schema.yml
```

All GitHub Actions CI checks must pass before merging a Pull Request.

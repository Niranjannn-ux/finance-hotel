## Summary
<!-- Briefly describe what changed and why -->

## Scope
- [ ] Backend / Financial Services
- [ ] REST API / Serializers / Permissions
- [ ] Database Models / Migrations
- [ ] Frontend (Templates / CSS / JS)
- [ ] Thermal Printing (58mm ESC/POS)
- [ ] Tests / Documentation

## Verification Checklist
- [ ] `pytest` passes locally against PostgreSQL
- [ ] `python manage.py makemigrations --check --dry-run` reports no missing migrations
- [ ] `python manage.py spectacular --file /tmp/schema.yml` runs with 0 errors
- [ ] All monetary calculations use Python `Decimal` in backend `services.py` (no floats, no frontend-only totals)
- [ ] Financial changes write to `AuditLog` and preserve soft-cancellation
- [ ] No secrets, `.env`, or `venv/` files included in the diff

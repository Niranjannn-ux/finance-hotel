"""Decimal financial validators and quantization helpers."""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from django.core.exceptions import ValidationError

TWO_PLACES = Decimal("0.01")
ZERO = Decimal("0.00")


def to_decimal(value) -> Decimal:
    """Safely convert input to Decimal without float precision loss."""
    if isinstance(value, float):
        raise ValidationError("Floating-point values are not permitted for monetary amounts.")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError("Invalid monetary amount.") from exc
    if not dec.is_finite():
        raise ValidationError("Monetary amount must be a finite number.")
    return dec.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def quantize_money(value: Decimal | int | str) -> Decimal:
    """Normalize a monetary Decimal value to two decimal places."""
    if value is None:
        return ZERO
    if isinstance(value, Decimal):
        return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    return to_decimal(value)


def validate_positive_amount(value) -> None:
    """Reject zero, negative, or non-finite transaction amounts."""
    dec = to_decimal(value)
    if dec <= ZERO:
        raise ValidationError("Amount must be greater than 0.00.")


def validate_non_negative_amount(value) -> None:
    """Reject negative or non-finite balance amounts."""
    dec = to_decimal(value)
    if dec < ZERO:
        raise ValidationError("Balance amount cannot be negative.")

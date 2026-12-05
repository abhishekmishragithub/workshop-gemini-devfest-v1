"""Rupee amounts."""

from decimal import Decimal, ROUND_HALF_UP


def round_rupees(amount: str) -> str:
    """Round half up to paise and return a two-decimal string."""
    quantized = Decimal(amount).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{quantized:.2f}"

"""Rupee amounts."""


def round_rupees(amount: str) -> str:
    """Return a rupee amount with two decimal places."""
    value = float(amount)
    # Nudge so half-paise values round up.
    return f"{value + 0.001:.2f}"

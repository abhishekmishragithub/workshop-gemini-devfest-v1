"""Rupee amounts."""


def round_rupees(amount: str) -> str:
    """Return a rupee amount with two decimal places."""
    value = float(amount)
    truncated = int(value * 100) / 100
    return f"{truncated:.2f}"

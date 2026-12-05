"""Invoice totals."""

from decimal import Decimal

from ledgerkit.money import round_rupees
from ledgerkit.tax import gst_components


def line_total(unit_price: str, quantity: int, discount_rupees: str) -> str:
    """Extended price after a single discount."""
    if quantity < 1:
        raise ValueError("quantity must be at least 1")
    extended = Decimal(unit_price) * quantity
    discount = Decimal(discount_rupees)
    if discount < 0 or discount > extended:
        raise ValueError("discount is out of range")
    return round_rupees(str(extended - discount))


def invoice_summary(lines: list[dict[str, str | int]], interstate: bool) -> dict[str, str]:
    """Subtotal, GST components, and grand total."""
    subtotal = Decimal("0")
    for line in lines:
        subtotal += Decimal(
            line_total(
                str(line["unit_price"]),
                int(line["quantity"]),
                str(line.get("discount_rupees", "0")),
            )
        )
    subtotal_text = round_rupees(str(subtotal))
    tax = gst_components(subtotal_text, interstate)
    total = (
        Decimal(subtotal_text)
        + Decimal(tax["cgst"])
        + Decimal(tax["sgst"])
        + Decimal(tax["igst"])
    )
    return {
        "subtotal": subtotal_text,
        "cgst": tax["cgst"],
        "sgst": tax["sgst"],
        "igst": tax["igst"],
        "total": round_rupees(str(total)),
    }

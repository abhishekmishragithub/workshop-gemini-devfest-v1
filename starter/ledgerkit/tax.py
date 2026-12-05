"""GST splits."""

from decimal import Decimal

from ledgerkit.money import round_rupees


def gst_components(taxable_rupees: str, interstate: bool) -> dict[str, str]:
    """Return IGST, CGST, and SGST for a taxable rupee amount."""
    taxable = Decimal(taxable_rupees)
    total_tax = taxable * Decimal("0.09")
    if interstate:
        return {
            "igst": round_rupees(str(total_tax)),
            "cgst": "0.00",
            "sgst": "0.00",
        }
    half = total_tax / 2
    return {
        "igst": "0.00",
        "cgst": round_rupees(str(half)),
        "sgst": round_rupees(str(half)),
    }

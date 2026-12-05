"""GST splits."""

from decimal import Decimal

from ledgerkit.money import round_rupees


def gst_components(taxable_rupees: str, interstate: bool) -> dict[str, str]:
    """Return IGST, CGST, and SGST. The combined rate is 18 percent."""
    taxable = Decimal(taxable_rupees)
    total = taxable * Decimal("0.18")
    if interstate:
        return {
            "igst": round_rupees(str(total)),
            "cgst": "0.00",
            "sgst": "0.00",
        }
    half = total / 2
    return {
        "igst": "0.00",
        "cgst": round_rupees(str(half)),
        "sgst": round_rupees(str(half)),
    }

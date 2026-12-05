import pytest

from ledgerkit.invoice import invoice_summary, line_total


def test_discount_is_applied_once() -> None:
    assert line_total("50.00", 3, "10.00") == "140.00"


def test_rejects_bad_quantity_and_discount() -> None:
    with pytest.raises(ValueError):
        line_total("50.00", 0, "0.00")
    with pytest.raises(ValueError):
        line_total("50.00", 2, "150.00")


def test_invoice_total_includes_gst() -> None:
    summary = invoice_summary(
        [{"unit_price": "50.00", "quantity": 2, "discount_rupees": "10.00"}],
        interstate=False,
    )
    assert summary["subtotal"] == "90.00"
    assert summary["cgst"] == "8.10"
    assert summary["sgst"] == "8.10"
    assert summary["igst"] == "0.00"
    assert summary["total"] == "106.20"

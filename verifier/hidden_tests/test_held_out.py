"""Held-out tests. The fixer never sees this folder.

They check the same business rules as starter/tests with inputs the agent was
not shown, so a patch that only fits the visible examples fails here.
"""

import pytest

from ledgerkit.invoice import invoice_summary, line_total
from ledgerkit.money import round_rupees
from ledgerkit.tax import gst_components


@pytest.mark.parametrize(
    ("amount", "expected"),
    [
        ("2.0049", "2.00"),
        ("99.994", "99.99"),
        ("2.675", "2.68"),
        ("0.125", "0.13"),
        ("7", "7.00"),
    ],
)
def test_round_half_up_held_out(amount: str, expected: str) -> None:
    assert round_rupees(amount) == expected


def test_gst_on_odd_amount() -> None:
    assert gst_components("333.33", interstate=False) == {"igst": "0.00", "cgst": "30.00", "sgst": "30.00"}
    assert gst_components("333.33", interstate=True) == {"igst": "60.00", "cgst": "0.00", "sgst": "0.00"}


def test_discount_can_equal_extended_price() -> None:
    assert line_total("19.99", 2, "39.98") == "0.00"


def test_negative_discount_is_rejected() -> None:
    with pytest.raises(ValueError):
        line_total("10.00", 1, "-1.00")


def test_multi_line_interstate_invoice() -> None:
    summary = invoice_summary(
        [
            {"unit_price": "19.99", "quantity": 7},
            {"unit_price": "120.50", "quantity": 2, "discount_rupees": "20.00"},
        ],
        interstate=True,
    )
    assert summary == {
        "subtotal": "360.93",
        "cgst": "0.00",
        "sgst": "0.00",
        "igst": "64.97",
        "total": "425.90",
    }

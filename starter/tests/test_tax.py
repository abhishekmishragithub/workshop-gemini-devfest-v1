from ledgerkit.tax import gst_components


def test_intra_state_gst_is_split_18_percent() -> None:
    parts = gst_components("1000.00", interstate=False)
    assert parts == {"igst": "0.00", "cgst": "90.00", "sgst": "90.00"}


def test_interstate_gst_is_igst_only() -> None:
    parts = gst_components("1000.00", interstate=True)
    assert parts == {"igst": "180.00", "cgst": "0.00", "sgst": "0.00"}

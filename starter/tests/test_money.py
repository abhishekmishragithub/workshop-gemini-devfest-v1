from ledgerkit.money import round_rupees


def test_round_half_up() -> None:
    assert round_rupees("10.239") == "10.24"
    assert round_rupees("1.005") == "1.01"
    assert round_rupees("2.00") == "2.00"

# ledgerkit

Small billing library for a coffee co-op. The tests in `tests/` are the spec.
They fail on this tree. Repair `ledgerkit/` so they pass. Do not change the tests.

## Rules

* Money is a decimal rupee string. Round half up to two decimal places (paise).
* Intra-state GST is 18 percent, split equally into CGST and SGST. IGST is 0.00.
* Interstate GST is 18 percent IGST. CGST and SGST are 0.00.
* A line total is unit price times quantity, minus one discount amount.
  Quantity is an integer of at least 1. The discount cannot be negative and
  cannot exceed the extended price.
* The invoice total is the sum of line totals plus GST on that subtotal.

Run the tests from the repository root:

```bash
uv run pytest starter/tests -q
```

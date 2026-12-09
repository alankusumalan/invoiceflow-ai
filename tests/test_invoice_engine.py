import unittest
from decimal import Decimal
from invoice_engine import as_decimal, validate_amounts


def sample():
    return {
        "subtotal": 80000, "tax": 8800, "total": 88800,
        "items": [{"description": "Buku", "quantity": 2, "unit_price": 25000, "line_total": 50000},
                  {"description": "Pulpen", "quantity": 3, "unit_price": 10000, "line_total": 30000}],
    }


class InvoiceTests(unittest.TestCase):
    def test_decimal(self):
        self.assertEqual(as_decimal("120.50"), Decimal("120.50"))

    def test_missing_decimal(self):
        self.assertIsNone(as_decimal(None))

    def test_all_valid(self):
        self.assertTrue(all(c["ok"] is True for c in validate_amounts(sample())))

    def test_wrong_total(self):
        data = sample()
        data["total"] = 99999
        self.assertFalse(validate_amounts(data)[0]["ok"])

    def test_wrong_item_total(self):
        data = sample()
        data["items"][0]["line_total"] = 40000
        self.assertFalse(validate_amounts(data)[1]["ok"])

    def test_missing_tax(self):
        data = sample()
        data["tax"] = None
        self.assertIsNone(validate_amounts(data)[0]["ok"])

    def test_incomplete_items(self):
        data = sample()
        data["items"] = []
        self.assertIsNone(validate_amounts(data)[-1]["ok"])


if __name__ == "__main__":
    unittest.main()

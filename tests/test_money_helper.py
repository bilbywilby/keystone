import unittest
from decimal import Decimal
from wildcards.money import to_cents, to_decimal


class MoneyHelperTests(unittest.TestCase):
    def test_to_cents_int_and_strings(self):
        self.assertEqual(to_cents(1234, "x"), 1234)
        self.assertEqual(to_cents("1234", "x"), 1234)
        self.assertEqual(to_cents("12.34", "x"), 1234)
        self.assertEqual(to_cents("$1,234.56", "x"), 123456)
        self.assertEqual(to_cents(Decimal("99"), "x"), 99)

    def test_to_cents_rejects_bool_float_bad(self):
        for bad in (True, False, 12.34, "abc", "", "12.34.56"):
            with self.assertRaises(ValueError):
                to_cents(bad, "x")

    def test_to_decimal(self):
        self.assertEqual(to_decimal(5, "x"), Decimal("5"))
        self.assertEqual(to_decimal("5.5", "x"), Decimal("5.5"))
        self.assertEqual(to_decimal("$1,200.00", "x"), Decimal("1200.00"))
        with self.assertRaises(ValueError):
            to_decimal(False, "x")
        with self.assertRaises(ValueError):
            to_decimal(1.2, "x")


if __name__ == "__main__":
    unittest.main()

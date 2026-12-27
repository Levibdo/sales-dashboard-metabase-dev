import csv
import hashlib
import tempfile
import unittest
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

from generate import generate


class GeneratorTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = generate(self.root)
        with self.path.open(encoding="utf-8", newline="") as stream:
            self.rows = list(csv.DictReader(stream))

    def test_deterministic_bytes(self):
        other = self.root / "second"
        other.mkdir()
        self.assertEqual(self.path.read_bytes(), generate(other).read_bytes())

    def test_preserves_output(self):
        original = self.path.read_bytes()
        with self.assertRaises(FileExistsError):
            generate(self.root)
        self.assertEqual(original, self.path.read_bytes())

    def test_reference_and_header(self):
        reference = Path("examples/sales.csv").read_bytes()
        self.assertEqual(hashlib.sha256(reference).hexdigest(),
                         "d3780518943883d2d08a97295d1ab3e7dfb422a412512602f1752127000b9334")
        self.assertEqual(reference.splitlines()[0], self.path.read_bytes().splitlines()[0])

    def test_year_and_orders(self):
        orders = {}
        keys = set()
        for row in self.rows:
            self.assertEqual(len(row), 9)
            self.assertTrue(all(row.values()))
            day = date.fromisoformat(row["order_date"])
            self.assertEqual(day.year, 2025)
            order = row["order_id"]
            self.assertEqual(orders.setdefault(order, day), day)
            keys.add((order, row["item_id"]))
        self.assertEqual(len(keys), len(self.rows))
        self.assertGreater(len(keys), len(orders))
        self.assertEqual(Counter(d.month for d in orders.values()),
                         {month: 20 for month in range(1, 13)})

    def test_catalog_and_precision(self):
        products, categories = {}, {}
        for row in self.rows:
            self.assertRegex(row["quantity"], r"^[1-5]$")
            self.assertRegex(row["unit_price"], r"^[0-9]+\.[0-9]{2}$")
            price = Decimal(row["unit_price"])
            self.assertEqual(price.as_tuple().exponent, -2)
            category = row["category_id"]
            label = row["category_name"]
            self.assertEqual(categories.setdefault(category, label), label)
            values = row["product_name"], category, price
            self.assertEqual(products.setdefault(row["product_id"], values), values)
        self.assertEqual(len(products), 8)
        self.assertEqual(len(categories), 3)
        self.assertEqual(products["001"][2], Decimal("10.25"))
        self.assertEqual(products["004"][2], Decimal("0.00"))

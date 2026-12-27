import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from generate import COLUMNS
from src.source import InputError, Rejection, classify, extract

HEADER = ",".join(COLUMNS) + "\n"
ROW = "0001,01,2024-02-29,001,NA,01,Casa,1,2.50"


class SourceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "input.csv"

    def batch(self, *rows):
        self.path.write_text(HEADER + "\n".join(rows), encoding="utf-8")
        return classify(extract(self.path))

    def test_structure(self):
        with self.assertRaises(InputError):
            extract(self.path)
        for text in ["", "outro\n", HEADER * 2, HEADER + "\n", HEADER + ROW + ",",
                     HEADER + "1,2", HEADER + ROW + '"', HEADER + '"', HEADER + ROW + "\0",
                     HEADER.replace("\n", "\r")]:
            with self.subTest(text=text):
                self.path.write_bytes(text.encode())
                with self.assertRaises(InputError):
                    extract(self.path)
        self.path.write_bytes(b"\xff")
        with self.assertRaises(InputError):
            extract(self.path)
        self.assertEqual(self.batch().read, 0)

    def test_raw_and_logical_origin(self):
        original = (HEADER + ROW.replace("NA", '" A, ""B""\nC "')
                    + "\n" + ROW.replace(",1,2.50", ",0,2.50")).replace("\n", "\r\n")
        self.path.write_bytes(original.encode("utf-8-sig"))
        frame = extract(self.path)
        saved = frame.copy(deep=True)
        batch = classify(frame)
        self.assertTrue(saved.equals(frame))
        self.assertEqual(batch.candidates[1].product_name, 'A, "B"\r\nC')
        self.assertEqual(batch.rejected, [Rejection(2, "quantity", "invalid_quantity")])
        self.assertEqual(self.path.read_bytes(), original.encode("utf-8-sig"))

    def test_identifiers_and_prices(self):
        item = self.batch(ROW.replace("0001", " \t0001 ").replace("2.50", "2.5")).candidates[1]
        self.assertEqual(item.key, ("0001", "01"))
        self.assertEqual(item.product_name, "NA")
        self.assertEqual(item.order_date, date(2024, 2, 29))
        self.assertIsInstance(item.unit_price, Decimal)
        self.assertEqual(str(item.unit_price), "2.50")
        for price in ("0", "9999999999.99"):
            self.assertEqual(self.batch(ROW.replace("2.50", price)).candidates[1].unit_price,
                             Decimal(price))
        self.assertEqual(self.batch(ROW.replace(",1,", ",2147483647,")).candidates[1].quantity,
                         2147483647)

    def test_missing_and_invalid(self):
        errors = self.batch(",".join([" \t"] * 9)).rejected
        self.assertEqual(errors, [Rejection(1, name, "missing_field") for name in COLUMNS])
        for index, invalid in [
            (2, ["2025-02-29", "2024-2-29", "0000-01-01"]),
            (7, ["0", "-2", "1.0", "１", "2147483648", "9" * 5000]),
            (8, ["-1", "1.000", "1.005", "1e2", "NaN", "Infinity", "10000000000", '"1,2"']),
        ]:
            for text in invalid:
                with self.subTest(field=index, value=text):
                    fields = ROW.split(",")
                    fields[index] = text
                    self.assertEqual(self.batch(",".join(fields)).rejected,
                                     [Rejection(1, COLUMNS[index], "invalid_" + COLUMNS[index])])

    def test_key_before_entities_before_copies(self):
        copy = ROW.replace("NA", " NA ").replace("2.50", "2.5")
        self.assertEqual(self.batch(ROW, copy).duplicates, {2: 1})
        other = ROW.replace("0001", "0002")
        result = self.batch(ROW, copy, ROW.replace("NA", "outro"), other)
        self.assertEqual(list(result.candidates), [4])
        self.assertEqual(result.duplicates, {})
        self.assertEqual(result.rejected, [Rejection(i, "item_id", "key_conflict")
                                           for i in (1, 2, 3)])

    def test_simultaneous_conflicts(self):
        row = "0001,02,2024-03-01,001,Outro,01,Outra,2,1"
        result = self.batch(ROW, ROW, row)
        self.assertEqual(result.duplicates, {})
        self.assertEqual(result.rejected, [
            Rejection(n, field, "batch_conflict") for n in (1, 2, 3)
            for field in ("order_id", "product_id", "category_id")
        ])

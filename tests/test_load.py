import json
import os
import tempfile
import unittest
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql

from generate import generate
from src.load import SQL, UncertainCommit, connect, load, main
from src.source import Rejection, classify, extract


@unittest.skipUnless(os.getenv("DASHBOARD_TEST") == "isolated", "Use bash tests/loading.sh")
class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.name = "test_" + uuid4().hex
        with connect() as admin:
            admin.autocommit = True
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.db = connect(self.name)
        self.db.autocommit = True
        self.addCleanup(self.db.close)
        self.sample = classify(extract(Path("examples/sales.csv")))

    def snapshot(self):
        return self.db.execute("SELECT * FROM public.sales_items ORDER BY 1,2").fetchall()

    def query(self, name):
        return self.db.execute((SQL / name).read_text()).fetchall()

    def replay(self, batch):
        first = load(batch, self.name)
        self.assertEqual(first.counts, dict(read=batch.read, accepted=batch.read, rejected=0,
                                            duplicates=0, inserted=batch.read, unchanged=0))
        before = self.snapshot()
        self.assertEqual(before, sorted(batch.candidates.values()))
        self.assertEqual(load(batch, self.name).counts,
                         dict(first.counts, inserted=0, unchanged=batch.read))
        self.assertEqual(self.snapshot(), before)

    def test_control(self):
        self.replay(self.sample)
        rows = self.snapshot()
        self.assertEqual((len(rows), len({r[0] for r in rows}), sum(r[7] for r in rows),
                          sum(r[7] * r[8] for r in rows)), (11, 6, 20, Decimal("269.50")))
        self.assertEqual([(d.month, *values) for d, *values in self.query("monthly.sql")], [
            (1, 4, 2, 5, Decimal("70.00")), (2, 3, 2, 7, Decimal("95.00")),
            (3, 0, 0, 0, Decimal("0.00")), (4, 4, 2, 8, Decimal("104.50")),
        ])
        self.assertEqual(self.query("categories.sql"), [
            ("01", "Papelaria", 6, 4, 13, Decimal("179.50")),
            ("02", "Casa", 5, 4, 7, Decimal("90.00")),
        ])

    def test_annual(self):
        with tempfile.TemporaryDirectory() as temp:
            batch = classify(extract(generate(Path(temp))))
        self.replay(batch)
        rows = self.snapshot()
        self.assertEqual((len(rows), len({r[0] for r in rows}), len({r[3] for r in rows}),
                          len({r[5] for r in rows}), len({r[2].month for r in rows})),
                         (602, 240, 8, 3, 12))
        total = sum(row[7] * row[8] for row in rows)
        for name in ("monthly.sql", "categories.sql"):
            self.assertEqual(sum(row[-1] for row in self.query(name)), total)

    def test_existing_data_and_bound_fields(self):
        load(self.sample, self.name)
        before = self.snapshot()
        item = self.sample.candidates[1]
        for field, changes in [
            ("item_id", dict(quantity=4)),
            ("order_id", dict(item_id="03", order_date=item.order_date.replace(day=2))),
            ("product_id", dict(item_id="03", product_name="Novo")),
            ("category_id", dict(item_id="03", category_name="Outra")),
        ]:
            batch = replace(self.sample, read=1, candidates={1: item._replace(**changes)})
            result = load(batch, self.name)
            self.assertEqual(result.rejected, [Rejection(1, field, "target_conflict")])
            self.assertEqual(self.snapshot(), before)
        unusual = item._replace(order_id="00' %s --", product_id="Y", product_name="D'água")
        load(replace(self.sample, read=1, candidates={1: unusual}), self.name)
        self.assertIn(unusual, self.snapshot())

    def test_rollback_after_insert(self):
        item = self.sample.candidates[1]._replace(order_id="anterior")
        load(replace(self.sample, read=1, candidates={1: item}), self.name)
        self.db.execute("CREATE SEQUENCE attempts")
        self.db.execute("""ALTER TABLE public.sales_items ADD CONSTRAINT fail_second
                           CHECK (nextval('attempts') <> 2) NOT VALID""")
        with self.assertRaises(psycopg.errors.CheckViolation):
            load(self.sample, self.name)
        self.assertEqual(self.db.execute("SELECT last_value FROM attempts").fetchone(), (2,))
        self.assertEqual(self.snapshot(), [item])
        self.assertEqual(load(self.sample, self.name).counts["inserted"], 11)

    def test_empty_and_rejected_reports(self):
        with tempfile.TemporaryDirectory() as temp, patch("src.load.connect",
                                                         side_effect=lambda _: connect(self.name)):
            source = Path(temp) / "source.csv"
            header, row, *_ = Path("examples/sales.csv").read_text().splitlines()
            for size in (0, 1):
                output = Path(temp) / str(size)
                original = header + "\n" + (row.rsplit(",", 2)[0] + ",0,-1\n") * size
                source.write_text(original)
                self.assertEqual(main([str(source), "--output", str(output)]), 0)
                folder, = output.iterdir()
                self.assertEqual(json.loads((folder / "summary.json").read_text()),
                                 dict(run_id=folder.name, read=size, accepted=0, rejected=size,
                                      duplicates=0, inserted=0, unchanged=0))
                self.assertEqual((folder / "rejected.csv").read_text(),
                                 "record_number,field,reason\n" +
                                 "1,quantity,invalid_quantity\n1,unit_price,invalid_unit_price\n" * size)
                self.assertEqual(self.snapshot(), [])
                self.assertEqual(source.read_text(), original)

    def test_mixed_batch_and_replay(self):
        # Um candidato divergente, sua cópia, dois erros e um novo pedido.
        load(self.sample, self.name)
        original = self.snapshot()
        header, row, *_ = Path("examples/sales.csv").read_text().splitlines()
        conflict = row.replace(",2,10.25", ",3,10.25")
        bad = row.replace(",2,10.25", ",0,-1")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "mixed.csv"
            path.write_text("\n".join([header, conflict, conflict, bad,
                                       row.replace("0001", "9999")]))
            batch = classify(extract(path))
        for inserted in [1, 0]:
            result = load(batch, self.name)
            self.assertEqual(result.counts, dict(read=4, accepted=1, rejected=2,
                                                 duplicates=1, inserted=inserted,
                                                 unchanged=1-inserted))
            self.assertEqual(result.rejected, [
                Rejection(1, "item_id", "target_conflict"),
                Rejection(3, "quantity", "invalid_quantity"),
                Rejection(3, "unit_price", "invalid_unit_price"),
            ])
            self.assertEqual(self.snapshot()[:-1], original)

    def test_lost_commit_response(self):
        commit = psycopg.Connection.commit

        def lose_reply(db):
            commit(db)
            raise psycopg.OperationalError("Resposta indisponível")

        with patch.object(psycopg.Connection, "commit", lose_reply):
            with self.assertRaises(UncertainCommit):
                load(self.sample, self.name)
        self.assertEqual(load(self.sample, self.name).counts["unchanged"], 11)

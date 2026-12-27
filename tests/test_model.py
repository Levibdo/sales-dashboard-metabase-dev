"""Integração com bancos vazios do projeto de testes, sem acesso ao host."""

import os
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import psycopg
from psycopg import sql

from generate import generate
from src.load import connect, load
from src.model import refresh
from src.source import classify, extract


@unittest.skipUnless(os.getenv("DASHBOARD_TEST") == "isolated", "Use bash tests/loading.sh")
class ModelTests(unittest.TestCase):
    def setUp(self):
        self.name = "model_" + uuid4().hex
        with connect() as admin:
            admin.autocommit = True
            admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(self.name)))
        self.db = connect(self.name)
        self.db.autocommit = True
        self.addCleanup(self.db.close)

    def check_model(self, path, coverage, totals, dimensions, last):
        batch = classify(extract(path))
        load(batch, self.name)
        for _ in range(2):
            self.assertEqual(refresh(coverage, self.name), totals)
            for table in ["fact_item", "v_items"]:
                query = sql.SQL("""
                    SELECT count(*), count(DISTINCT (order_id,item_id)),
                           count(DISTINCT order_id), sum(quantity), sum(quantity*unit_price)
                    FROM analytics.{}
                """).format(sql.Identifier(table))
                self.assertEqual(self.db.execute(query).fetchone(), (totals[0], *totals))
            self.assertEqual(self.db.execute("""
                SELECT (SELECT count(*) FROM analytics.dim_product),
                       (SELECT count(*) FROM analytics.dim_category),
                       (SELECT count(*) FROM analytics.v_months)
            """).fetchone(), dimensions)
            self.assertEqual(self.db.execute("""
                SELECT min(day), max(day), count(DISTINCT day) FROM analytics.dim_calendar
            """).fetchone(), (date(2025, 1, 1), last, last.timetuple().tm_yday))
            rows = self.db.execute("""
                SELECT order_id, item_id, order_date, product_id, product_name,
                       category_id, category_name, quantity, unit_price
                FROM analytics.v_items ORDER BY order_id,item_id
            """).fetchall()
            self.assertEqual(rows, sorted(batch.candidates.values()))

    def test_sample(self):
        self.check_model(Path("examples/sales.csv"), "sample",
                         (11, 6, 20, Decimal("269.50")), (4, 2, 4), date(2025, 4, 30))
        self.assertEqual(self.db.execute("""
            SELECT count(DISTINCT c.day), count(v.item_id)
            FROM analytics.dim_calendar c LEFT JOIN analytics.v_items v ON v.order_date=c.day
            WHERE c.month_start = DATE '2025-03-01'
        """).fetchone(), (31, 0))
        for field, value in [("order_date", date(2025, 5, 1)), ("product_id", "missing")]:
            with self.assertRaises(psycopg.errors.ForeignKeyViolation):
                self.db.execute(sql.SQL("UPDATE analytics.fact_item SET {}=%s").format(
                    sql.Identifier(field)), (value,))
        with self.assertRaises(psycopg.errors.ForeignKeyViolation):
            self.db.execute("UPDATE analytics.dim_product SET category_id='missing'")

    def test_annual(self):
        with tempfile.TemporaryDirectory() as temp:
            self.check_model(generate(Path(temp)), "annual",
                             (602, 240, 1832, Decimal("31510.15")), (8, 3, 12), date(2025, 12, 31))
        with self.assertRaises(ValueError):
            refresh("sample", self.name)
        self.assertEqual(self.db.execute("SELECT count(*) FROM analytics.v_items").fetchone(), (602,))

    def test_declared_range_and_incremental_load(self):
        load(classify(extract(Path("examples/sales.csv"))), self.name)
        refresh("annual", self.name)
        self.assertEqual(self.db.execute("SELECT count(*) FROM analytics.dim_calendar").fetchone(),
                         (365,))
        self.db.execute("""INSERT INTO public.sales_items VALUES
            ('new','01','2025-12-01','001','Caderno Aurora','01','Papelaria',1,0)""")
        self.assertEqual(refresh("annual", self.name), (12, 7, 21, Decimal("269.50")))
        # Simula alteração fora do contrato de carga incremental.
        self.db.execute("UPDATE public.sales_items SET quantity=2 WHERE order_id='new'")
        with self.assertRaises(psycopg.errors.RaiseException):
            refresh("annual", self.name)
        self.assertEqual(self.db.execute(
            "SELECT quantity FROM analytics.v_items WHERE order_id='new'").fetchone(), (1,))

    def test_reader(self):
        load(classify(extract(Path("examples/sales.csv"))), self.name)
        refresh("sample", self.name)
        with psycopg.connect(host="analytics", dbname=self.name, user="metabase_reader",
                              password=os.environ["READER_PASSWORD"], autocommit=True) as reader:
            self.assertEqual(reader.execute("SHOW transaction_read_only").fetchone(), ("on",))
            reader.execute("SET default_transaction_read_only = off")
            self.assertEqual(reader.execute("SHOW transaction_read_only").fetchone(), ("off",))
            for table in ("fact_item", "dim_calendar", "dim_product", "dim_category",
                          "v_items", "v_months"):
                self.assertTrue(reader.execute(sql.SQL("SELECT 1 FROM analytics.{} LIMIT 1")
                                               .format(sql.Identifier(table))).fetchone())
            for statement in [
                "INSERT INTO analytics.fact_item VALUES ('x','1','2025-01-01','001',1,1)",
                "UPDATE analytics.fact_item SET quantity=2",
                "DELETE FROM analytics.fact_item",
                "UPDATE analytics.dim_product SET product_name='outro'",
                "DELETE FROM analytics.dim_category",
                "DELETE FROM analytics.dim_calendar",
                "CREATE TABLE analytics.extra(id int)",
                "SELECT * FROM public.sales_items",
            ]:
                with self.subTest(statement=statement), self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    reader.execute(statement)

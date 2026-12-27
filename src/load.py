"""Carga por lote e relatórios locais de itens de pedido."""

import argparse
import csv
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import psycopg

from .source import DEPENDENCIES, Batch, InputError, Item, Rejection, classify, extract

SQL = Path(__file__).resolve().parents[1] / "sql"
INSERT = """
    INSERT INTO public.sales_items
    (order_id, item_id, order_date, product_id, product_name, category_id,
     category_name, quantity, unit_price)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
"""


class UncertainCommit(RuntimeError):
    pass


@dataclass
class Result:
    counts: dict[str, int]
    rejected: list[Rejection]


def connect(database="sales"):
    return psycopg.connect(host="analytics", port=5432, dbname=database,
                           user="sales_admin", password=os.environ["ANALYTICS_PASSWORD"],
                           connect_timeout=5)


def _reconcile(db, batch: Batch) -> Result:
    db.execute((SQL / "items.sql").read_text(encoding="utf-8"))
    # Um escritor por vez. Comparar também entidades em outras chaves de item.
    db.execute("LOCK TABLE public.sales_items IN SHARE ROW EXCLUSIVE MODE")
    candidates = batch.candidates.values()
    keys = ([*{i.order_id for i in candidates}],
            [*{i.product_id for i in candidates}],
            [*{i.category_id for i in candidates}])
    rows = db.execute("""
        SELECT order_id, item_id, order_date, product_id, product_name,
               category_id, category_name, quantity, unit_price
        FROM public.sales_items
        WHERE order_id = ANY(%s) OR product_id = ANY(%s) OR category_id = ANY(%s)
    """, keys)
    existing = {}
    entities = {field: {} for field in DEPENDENCIES}
    for row in rows:
        item = Item(*row)
        existing[item.key] = item
        for field, value in DEPENDENCIES.items():
            key = getattr(item, field)
            if entities[field].setdefault(key, value(item)) != value(item):
                raise RuntimeError("Inconsistência no destino.")

    rejected = batch.rejected.copy()
    inserts = []
    unchanged = 0
    for number, item in batch.candidates.items():
        if item.key in existing:
            if existing[item.key] == item:
                unchanged += 1
            else:
                rejected.append(Rejection(number, "item_id", "target_conflict"))
            continue
        errors = []
        for field, value in DEPENDENCIES.items():
            key = getattr(item, field)
            if key in entities[field] and entities[field][key] != value(item):
                errors.append(Rejection(number, field, "target_conflict"))
        if errors:
            rejected.extend(errors)
        else:
            inserts.append(item)

    rejected.sort(key=lambda error: error.record_number)
    counts = dict(read=batch.read, accepted=len(inserts) + unchanged,
                  rejected=len({e.record_number for e in rejected}),
                  duplicates=len(batch.duplicates), inserted=len(inserts), unchanged=unchanged)
    if batch.read != counts["accepted"] + counts["rejected"] + counts["duplicates"]:
        raise RuntimeError("Contagens inconsistentes.")
    with db.cursor() as cursor:
        cursor.executemany(INSERT, inserts)
    return Result(counts, rejected)


def load(batch: Batch, database="sales") -> Result:
    db = connect(database)
    try:
        try:
            result = _reconcile(db, batch)
        except Exception:
            db.rollback()
            raise
        try:
            db.commit()
        except psycopg.Error:
            raise UncertainCommit from None
        return result
    finally:
        db.close()


def publish(directory: Path, result: Result, run_id: str):
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as temp:
        folder = Path(temp)
        with (folder / "rejected.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(Rejection._fields)
            writer.writerows(result.rejected)
        summary = dict(run_id=run_id, **result.counts)
        (folder / "summary.json").write_text(json.dumps(summary, indent=2) + "\n",
                                             encoding="utf-8")
        folder.rename(directory / run_id)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Carregar itens no PostgreSQL analítico.")
    parser.add_argument("csv", type=Path)
    parser.add_argument("--output", type=Path, default=Path("output"))
    args = parser.parse_args(argv)
    try:
        batch = classify(extract(args.csv))
        result = load(batch)
    except InputError as error:
        print(error, file=sys.stderr)
        return 2
    except UncertainCommit:
        print("Confirmação incerta. Reconcilie as chaves antes de informar totais.", file=sys.stderr)
        return 3
    except psycopg.Error:
        print("Falha de conexão ou SQL antes da confirmação.", file=sys.stderr)
        return 3
    except Exception:
        print("Falha interna. Confira a configuração e o destino.", file=sys.stderr)
        return 1

    run_id = uuid4().hex
    print("Carga confirmada", run_id, result.counts)
    try:
        publish(args.output, result, run_id)
    except OSError:
        print("Carga confirmada, falha ao gravar relatórios. Confira a saída.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Gera exclusivamente a demonstração fictícia de 2025."""

from calendar import monthrange
from datetime import date
from decimal import Decimal
from pathlib import Path
from random import Random

import pandas as pd

COLUMNS = (
    "order_id", "item_id", "order_date", "product_id", "product_name",
    "category_id", "category_name", "quantity", "unit_price",
)
# Produto, nome, categoria, nome da categoria e preço em centavos.
CATALOG = (
    ("001", "Caderno Aurora", "01", "Papelaria", 1025),
    ("002", "Estojo Brisa", "01", "Papelaria", 1950),
    ("003", "Caneca Lua", "02", "Casa", 1500),
    ("004", "Porta-copo Sol", "02", "Casa", 0),
    ("005", "Lápis Horizonte", "01", "Papelaria", 395),
    ("006", "Vaso Névoa", "02", "Casa", 3280),
    ("007", "Bolsa Vento", "03", "Acessórios", 4990),
    ("008", "Chaveiro Estrela", "03", "Acessórios", 850),
)


def items():
    rng = Random(2025)
    for month in range(1, 13):
        days = monthrange(2025, month)[1]
        for number in range(1, 21):
            order = f"2025{month:02}{number:03}"
            day = date(2025, month, rng.randint(1, days)).isoformat()
            products = rng.sample(CATALOG, rng.randint(1, 4))
            for index, (code, name, category, label, cents) in enumerate(products, 1):
                price = Decimal(cents).scaleb(-2)
                yield (order, f"{index:02}", day, code, name, category, label,
                       rng.randint(1, 5), f"{price:.2f}")


def generate(directory: Path) -> Path:
    """Preserva qualquer arquivo anterior ao criar a saída."""
    target = directory / "sales_2025.csv"
    frame = pd.DataFrame.from_records(items(), columns=COLUMNS)
    frame.to_csv(target, index=False, encoding="utf-8", lineterminator="\n", mode="x")
    return target


if __name__ == "__main__":
    try:
        print(generate(Path("/data")))
    except FileExistsError:
        raise SystemExit("sales_2025.csv já existe. Preserve a saída e use outra pasta.")

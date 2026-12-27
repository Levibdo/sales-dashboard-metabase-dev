"""Leitura estrita e classificação de itens antes do acesso ao destino."""

import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import pandas as pd

from generate import COLUMNS


class InputError(ValueError):
    """Erro estrutural sem reprodução do conteúdo de origem."""


class Item(NamedTuple):
    order_id: str
    item_id: str
    order_date: date
    product_id: str
    product_name: str
    category_id: str
    category_name: str
    quantity: int
    unit_price: Decimal

    @property
    def key(self):
        return self.order_id, self.item_id


class Rejection(NamedTuple):
    record_number: int
    field: str
    reason: str


@dataclass
class Batch:
    read: int
    candidates: dict[int, Item]
    rejected: list[Rejection]
    duplicates: dict[int, int]


def _lines(stream):
    # O modo estrito de csv.reader ainda aceita aspas soltas em campos sem aspas.
    quoted = False
    for line in stream:
        if "\0" in line or line.endswith("\r"):
            raise InputError("CSV contém byte NUL ou quebra de linha inválida.")
        for i, char in enumerate(line):
            if char == '"':
                if not quoted and i and line[i - 1] not in ',"':
                    raise InputError("Aspas inválidas no CSV.")
                quoted = not quoted
        yield line


def extract(path: Path) -> pd.DataFrame:
    rows = []
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(_lines(stream), strict=True)
            if next(reader, None) != list(COLUMNS):
                raise InputError("CSV vazio ou cabeçalho inválido.")
            for number, row in enumerate(reader, 1):
                if len(row) != len(COLUMNS) or row == list(COLUMNS):
                    raise InputError(f"Estrutura inválida no registro {number}.")
                rows.append(row)
    except (OSError, UnicodeError, csv.Error):
        raise InputError("Falha de leitura. Confira acesso, UTF-8 e estrutura do CSV.") from None
    return pd.DataFrame(rows, columns=COLUMNS, dtype="string",
                        index=pd.RangeIndex(1, len(rows) + 1, name="record_number"))


def _parse(field, text):
    if field == "order_date":
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
            raise ValueError
        return date.fromisoformat(text)
    if field == "quantity":
        digits = text.lstrip("0")
        if not re.fullmatch(r"[1-9][0-9]{0,9}", digits) or int(digits) > 2147483647:
            raise ValueError
        return int(digits)
    if field == "unit_price":
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", text):
            raise ValueError
        value = Decimal(text)
        if value > Decimal("9999999999.99"):
            raise ValueError
        return value.quantize(Decimal("0.01"))
    return text


# Cada código determina uma única descrição (ou data) no lote e no destino.
DEPENDENCIES = {
    "order_id": lambda item: item.order_date,
    "product_id": lambda item: (item.product_name, item.category_id),
    "category_id": lambda item: item.category_name,
}


def classify(data: pd.DataFrame) -> Batch:
    batch = Batch(len(data), {}, [], {})
    groups = defaultdict(list)
    for number, *fields in data.itertuples(name=None):
        values = []
        for field, raw in zip(COLUMNS, fields, strict=True):
            text = raw.strip(" \t")
            if not text:
                batch.rejected.append(Rejection(number, field, "missing_field"))
                continue
            try:
                values.append(_parse(field, text))
            except ValueError:
                batch.rejected.append(Rejection(number, field, "invalid_" + field))
        if len(values) == len(COLUMNS):
            item = Item(*values)
            groups[item.key].append((number, item))

    consistent = []
    for group in groups.values():
        if any(item != group[0][1] for _, item in group):
            batch.rejected.extend(Rejection(n, "item_id", "key_conflict") for n, _ in group)
        else:
            consistent.extend(group)

    # Detectar todas as divergências antes de excluir qualquer grupo.
    conflicts = defaultdict(list)
    for field, value in DEPENDENCIES.items():
        versions = defaultdict(set)
        for _, item in consistent:
            versions[getattr(item, field)].add(value(item))
        for number, item in consistent:
            if len(versions[getattr(item, field)]) > 1:
                conflicts[number].append(Rejection(number, field, "batch_conflict"))

    first = {}
    for number, item in sorted(consistent):
        if number in conflicts:
            batch.rejected.extend(conflicts[number])
        elif item.key in first:
            batch.duplicates[number] = first[item.key]
        else:
            first[item.key] = number
            batch.candidates[number] = item
    batch.rejected.sort(key=lambda error: error.record_number)
    return batch

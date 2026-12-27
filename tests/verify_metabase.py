"""Verificação da API apenas na instalação nova e isolada de tests/smoke.sh."""

import json
import os
import secrets
import sys
from decimal import Decimal
from pathlib import Path
from uuid import uuid4
from http.client import HTTPConnection


def request(path, body=None, session=None):
    headers = {"Content-Type": "application/json"}
    if session:
        headers["X-Metabase-Session"] = session
    connection = HTTPConnection("127.0.0.1", 3000, timeout=90)
    try:
        connection.request("GET" if body is None else "POST", "/api/" + path,
                           None if body is None else json.dumps(body), headers)
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            # Respostas de diagnóstico podem incluir dados de conexão.
            raise SystemExit(f"Falha na API {path}: HTTP {response.status}")
        return json.load(response, parse_float=Decimal)
    finally:
        connection.close()


def verify():
    password = os.environ["READER_PASSWORD"]
    token = request("session/properties").get("setup-token")
    if not token:
        raise SystemExit("O teste exige instalação nova do Metabase.")
    session = request("setup", {
        "token": token,
        "user": {"first_name": "Teste", "last_name": "Local",
                 "email": "smoke@example.com", "password": secrets.token_hex(24) + "Az9!"},
        "prefs": {"site_name": "Teste local"},
    })["id"]
    for name in ("sales", "sales_annual"):
        verify_database(session, password, name)


def verify_database(session, password, name):
    database = request("database", {
        "name": name, "engine": "postgres",
        "details": {"host": "analytics", "port": 5432, "dbname": name,
                    "user": "metabase_reader", "password": password, "ssl": False,
                    "schema-filters-type": "inclusion", "schema-filters-patterns": "analytics"},
    }, session)
    result = request("dataset", {
        "database": database["id"], "type": "native",
        "native": {"query": "SELECT current_user, current_database(), count(*) FROM analytics.v_items"},
    }, session)
    sample = name == "sales"
    expected = [11, 6, 20, Decimal("269.50"), Decimal("44.92")] if sample else [
        602, 240, 1832, Decimal("31510.15"), Decimal("131.29")]
    items, orders, units, revenue, ticket = expected
    if result.get("data", {}).get("rows") != [["metabase_reader", name, items]]:
        raise SystemExit("Leitor ou quantidade de itens incorretos.")

    def run(number, **filters):
        return query(session, database["id"], number, filters)

    for number, value in enumerate([revenue, orders, units, ticket], 1):
        check(run(number) == [[value]], f"{name} I0{number}")
    monthly = run(5)
    for number, size in [(5, 4 if sample else 12), (6, 4 if sample else 8),
                         (7, 2 if sample else 3)]:
        rows = monthly if number == 5 else run(number)
        check(len(rows) == size and sum(r[1 if number == 5 else -1] for r in rows) == revenue,
              f"{name} I0{number} reconciliação")
    if not sample:
        from verify_dashboard import verify_dashboard
        verify_dashboard(session, database["id"], request, check)
    if sample:
        verify_sample(run, monthly)
        reconcile(run)
    print(name, "I01–I07 conferidos pela API", expected)


def reconcile(run):
    cases = {
        "all": {},
        "mixed": dict(start_date="2025-01-01", end_date="2025-02-28",
                      products=["001", "002", "003"], categories=["01"]),
        "day": dict(start_date="2025-02-10", end_date="2025-02-10"),
        "march": dict(start_date="2025-03-01", end_date="2025-03-31"),
        "free": dict(products=["004"]),
        "empty": dict(products=["001"], categories=["02"]),
    }
    for line in sys.stdin:
        expected = json.loads(line, parse_float=Decimal)
        label = expected["id"]
        filters = cases.pop(label)
        totals = [run(i, **filters)[0][0] for i in range(1, 5)]
        months = [[row[0][:7], *row[1:]] for row in run(5, **filters)]
        products = run(6, **filters)
        categories = run(7, **filters)
        check(totals == expected["totals"], f"{label} I01–I04")
        check(months == expected["months"], f"{label} I05")
        check([[r[0], r[1], r[-1]] for r in products] ==
              [[i, *pair] for i, pair in enumerate(expected["products"], 1)], f"{label} I06")
        check([[r[0], r[-1]] for r in categories] == expected["categories"], f"{label} I07")
    check(not cases, "controle SQL incompleto")


def verify_sample(run, monthly):
    check([(str(r[0])[:7], *r[1:]) for r in monthly] == [
        ("2025-01", 70, None), ("2025-02", 95, Decimal("35.71")),
        ("2025-03", 0, -100), ("2025-04", Decimal("104.50"), None)], "série")
    check([(r[0], r[1], r[-1]) for r in run(6)] == [
        (1, "002", Decimal("97.50")), (2, "003", 90), (3, "001", 82), (4, "004", 0)
    ], "ranking")
    check([(r[0], r[-1]) for r in run(7)] == [
        ("01", Decimal("179.50")), ("02", 90)], "categorias")
    for filters, expected in [
        (dict(categories=["01"]), [Decimal("179.50"), 4, 13, Decimal("44.88")]),
        (dict(categories=["02"]), [90, 4, 7, Decimal("22.50")]),
        (dict(products=["004"]), [0, 1, 1, 0]),
        (dict(products=["001"], categories=["02"]), [0, 0, 0, None]),
        (dict(start_date="2025-01-01", end_date="2025-01-31", categories=["01"]),
         [40, 2, 3, 20]),
        (dict(start_date="2025-02-10", end_date="2025-02-10"), [80, 1, 6, 80]),
    ]:
        for number, value in enumerate(expected, 1):
            check(run(number, **filters) == [[value]], f"I0{number} {filters}")
    check(run(2, products=["001", "002"], categories=["01"]) == [[4]], "união")
    for number in (6, 7):
        check(run(number, products=["001"], categories=["02"]) == [], "grupos vazios")
    for filters, expected in [
        (dict(start_date="2025-02-01", end_date="2025-02-28"), [[95, Decimal("35.71")]]),
        (dict(start_date="2025-02-10", end_date="2025-02-10"), [[80, None]]),
        (dict(start_date="2025-01-31", end_date="2025-02-28", categories=["01"]),
         [[Decimal("19.50"), None], [80, 100]]),
        (dict(products=["001"], categories=["02"]), [[0, None]] * 4),
        (dict(start_date="2025-05-01"), []),
    ]:
        check([row[1:] for row in run(5, **filters)] == expected, f"I05 {filters}")


def check(condition, label):
    if not condition:
        raise SystemExit(f"::error::Resultado incorreto na API do Metabase: {label}")


def query(session, database, number, filters):
    path, = Path("sql").glob(f"i0{number}_*.sql")
    tags = {}
    parameters = []
    for name in ("start_date", "end_date", "products", "categories"):
        is_date = name.endswith("_date")
        tags[name] = {"id": str(uuid4()), "name": name, "display-name": name,
                      "type": "date" if is_date else "text", "required": False}
        if name in filters:
            parameters.append({"type": "date/single" if is_date else "category",
                               "target": ["variable", ["template-tag", name]],
                               "value": filters[name]})
    result = request("dataset", {
        "database": database, "type": "native", "parameters": parameters,
        "native": {"query": path.read_text(), "template-tags": tags},
    }, session)
    check(result.get("status") == "completed", f"{path.name} {list(filters)}")
    return result["data"]["rows"]


if __name__ == "__main__":
    verify()

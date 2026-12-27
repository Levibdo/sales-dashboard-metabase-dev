"""Consultas reais dos cartões na instalação efêmera do smoke test."""
from decimal import Decimal

from dashboard import FILTERS, provision


def verify_dashboard(session, database, request, check):
    board = provision(session, database)
    again = provision(session, database)
    cards = board["dashcards"]
    check(board["id"] == again["id"] and len(cards) == 9 and
          {d["card_id"] for d in cards} == {d["card_id"] for d in again["dashcards"]},
          "reexecução")
    for d in cards:
        check({m["parameter_id"] for m in d["parameter_mappings"]} ==
              {key for key, _, _ in FILTERS}, "filtros globais")

    def run(**values):
        results = {}
        for d in cards:
            parameters = []
            for mapping in d["parameter_mappings"]:
                key = mapping["parameter_id"]
                if key in values:
                    kind = next(p["type"] for p in board["parameters"] if p["id"] == key)
                    parameters.append(dict(id=key, type=kind, value=values[key],
                                           target=mapping["target"]))
            path = f"dashboard/{board['id']}/dashcard/{d['id']}/card/{d['card_id']}/query"
            result = request(path, {"parameters": parameters}, session)
            check(result.get("status") == "completed", path)
            number = int(d["card"]["description"].split()[-1])
            results[number] = result["data"]["rows"]
        revenue = results[1][0][0]
        for index, column in [(5, 1), (6, -1), (7, -1), (8, -1), (9, 1)]:
            check(sum(row[column] for row in results[index]) == revenue, f"total {index}")
        check(results[2][0][0] == len({r[1] for r in results[8]}), "pedidos")
        check(results[3][0][0] == sum(r[6] for r in results[8]), "unidades")
        return results

    annual = run()
    check([annual[i][0][0] for i in range(1, 5)] ==
          [Decimal("31510.15"), 240, 1832, "R$ 131,29"], "KPIs")
    check([len(annual[i]) for i in range(5, 9)] == [12, 8, 3, 602], "grupos")
    feb = run(start_date="2025-02-01", end_date="2025-02-28")
    check(feb[9] == [["02/2025", Decimal("3350.75"), "+15,76%"]], "fevereiro")
    selected = run(products=["001", "002"], categories=["01"])
    check({r[3] for r in selected[8]} == {"001", "002"}, "produtos")
    empty = run(products=["001"], categories=["02"])
    check(empty[4] == [["N/D"]] and not empty[8] and len(empty[5]) == 12, "sem dados")

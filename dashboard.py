"""Provisionamento do painel local para Metabase Community v0.66.3."""

import argparse
import json
from getpass import getpass
from http.client import HTTPConnection
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parent
OWNER = "sales-dashboard-portfolio • gerenciado por dashboard.py"
COLLECTION = "Comercial · Indicadores de vendas · Portfólio"
FILTERS = [
    ("start_date", "Início", "date/single"),
    ("end_date", "Fim", "date/single"),
    ("products", "Produto · código", "string/="),
    ("categories", "Categoria · código", "string/="),
]
# Título, visualização, coluna, linha, largura e altura na grade de 24 colunas.
CARDS = [
    ("Faturamento total", "scalar", 0, 0, 6, 3),
    ("Pedidos distintos", "scalar", 6, 0, 6, 3),
    ("Unidades vendidas", "scalar", 12, 0, 6, 3),
    ("Ticket médio", "scalar", 18, 0, 6, 3),
    ("Evolução mensal · faturamento e variação", "combo", 0, 3, 16, 13),
    ("Ranking de produtos", "table", 0, 16, 12, 9),
    ("Faturamento por categoria", "bar", 12, 16, 12, 9),
    ("Itens de venda", "table", 0, 25, 24, 8),
    ("Comparação mensal", "table", 16, 3, 8, 13),
]
LABELS = dict(revenue="Faturamento", orders="Pedidos", units="Unidades",
              ticket="Ticket médio", month_start="Mês", variation_pct="Variação",
              position="Pos.", product_id="Código", product_name="Produto",
              category_name="Categoria", order_date="Data", order_id="Pedido",
              item_id="Item", quantity="Unidades", unit_price="Preço", item_total="Total")


def api(session, path, body=None, method=None):
    connection = HTTPConnection("127.0.0.1", 3000, timeout=90)
    try:
        connection.request(method or ("GET" if body is None else "POST"), "/api/" + path,
                           json.dumps(body) if body is not None else None,
                           {"Content-Type": "application/json", "X-Metabase-Session": session})
        response = connection.getresponse()
        if not 200 <= response.status < 300:
            raise RuntimeError(f"Falha em {path} (HTTP {response.status})")
        return json.loads(response.read() or "null")
    finally:
        connection.close()


def settings(number):
    columns = {}
    for field, label in LABELS.items():
        style = {"column_title": label, "number_separators": ",."}
        if field in ("revenue", "ticket", "unit_price", "item_total"):
            style.update(number_style="currency", currency="BRL", decimals=2)
        elif field == "variation_pct":
            style.update(suffix="%", decimals=2)
        columns[json.dumps(["name", field], separators=(",", ":"))] = style
    config = {"column_settings": columns}
    if number in (5, 7):
        config["graph.x_axis.title_text"] = "Mês" if number == 5 else "Categoria"
    if number == 7:
        config["graph.y_axis.title_text"] = "Faturamento (R$)"
    if number == 5:
        config.update({
            "graph.dimensions": ["month_start"], "graph.metrics": ["revenue", "variation_pct"],
            "series_settings": {
                "revenue": {"display": "bar", "color": "#2563A5", "title": "Faturamento (R$)"},
                "variation_pct": {"display": "line", "color": "#CF6328", "axis": "right",
                                  "title": "Variação (%)", "line.missing": "none"},
            },
        })
    if number == 7:
        config.update({"graph.dimensions": ["category_name"], "graph.metrics": ["revenue"],
                       "graph.colors": ["#138572"], "graph.show_values": True})
    return config


def dataset(database, number):
    source = 5 if number == 9 else number
    path, = (ROOT / "sql").glob(f"i0{source}_*.sql")
    query = path.read_text(encoding="utf-8")
    if number == 9:
        query = """SELECT to_char(month_start, 'MM/YYYY') AS "Mês", revenue,
                   coalesce(CASE WHEN variation_pct > 0 THEN '+' ELSE '' END ||
                            replace(variation_pct::text, '.', ',') || '%', 'N/D') AS "Variação"
                   FROM (""" + query + ") monthly ORDER BY month_start"
    if number == 4:
        query = ("SELECT coalesce('R$ ' || translate(to_char(ticket, "
                 "'FM999,999,999,999,999,999,999,999,999,990.00'), ',.', '.,'), "
                 "'N/D') AS ticket FROM (" + query + ") kpi")
    tags = {key: {"id": str(uuid5(NAMESPACE_URL, OWNER + key)), "name": key,
                  "display-name": label, "type": "date" if kind == "date/single" else "text",
                  "required": False}
            for key, label, kind in FILTERS}
    return {"database": database, "type": "native",
            "native": {"query": query, "template-tags": tags}}


def provision(session, database):
    def call(path, body=None, method=None):
        return api(session, path, body, method)

    source = call(f"database/{database}")
    if source["engine"] != "postgres" or source["details"].get("user") != "metabase_reader":
        raise ValueError("Selecione a fonte PostgreSQL de leitura do modelo.")
    marker = f"{OWNER} • fonte {database}"
    collections = [c for c in call("collection") if c["name"] == COLLECTION]
    if len(collections) > 1 or any(c.get("description") != marker for c in collections):
        raise ValueError("Coleção de outro projeto ou fonte. Operação cancelada.")
    folder = collections[0] if collections else call("collection", {
        "name": COLLECTION, "description": marker, "color": "#2563A5"})
    cid = folder["id"]
    items = call(f"collection/{cid}/items")
    if items.get("total", len(items["data"])) != len(items["data"]):
        raise ValueError("Coleção maior que a esperada.")
    objects = {}
    for item in items["data"]:
        model = item["model"]
        if model not in ("card", "dashboard"):
            raise ValueError("Objeto desconhecido na coleção exclusiva.")
        obj = call(f"{model}/{item['id']}")
        key = obj.get("description") or ""
        if key in objects or not key.startswith(marker + " • "):
            raise ValueError("Objeto alheio ou duplicado na coleção. Operação cancelada.")
        allowed = ["painel"] if model == "dashboard" else range(1, len(CARDS) + 1)
        if key not in {f"{marker} • {suffix}" for suffix in allowed}:
            raise ValueError("Identificação desconhecida.")
        objects[key] = obj

    def save(model, key, **fields):
        description = marker + " • " + key
        if description in objects:
            obj = objects[description]
            if obj["collection_id"] != cid or obj.get("model", model) != model:
                raise ValueError("Objeto incompatível.")
            return obj
        return call(model, dict(collection_id=cid, description=description, **fields))

    params = [{"id": key, "name": title, "slug": key, "type": kind,
               "sectionId": "date" if kind == "date/single" else "string"}
              for key, title, kind in FILTERS]
    board = save("dashboard", "painel", name="Vendas · Desempenho comercial",
                 parameters=params)
    path = f"dashboard/{board['id']}"
    existing = call(path)["dashcards"]
    owned = {obj["id"] for key, obj in objects.items() if key != marker + " • painel"}
    if any(d["card_id"] not in owned for d in existing):
        raise ValueError("Painel contém perguntas externas.")
    layout = []
    for number, (name, display, col, row, width, height) in enumerate(CARDS, 1):
        card = save("card", str(number), name=name, display=display,
                    dataset_query=dataset(database, number), visualization_settings=settings(number))
        if card["id"] in owned:
            call(f"card/{card['id']}", {"visualization_settings": settings(number),
                 "dataset_query": dataset(database, number), "display": display}, "PUT")
        mappings = [{"parameter_id": key, "card_id": card["id"],
                     "target": ["variable", ["template-tag", key]]} for key, _, _ in FILTERS]
        layout.append(dict(id=-number, card_id=card["id"], col=col, row=row,
                           size_x=width, size_y=height, visualization_settings={},
                           parameter_mappings=mappings))
    ids = {d["card_id"]: d["id"] for d in existing}
    for entry in layout:
        entry["id"] = ids.get(entry["card_id"], entry["id"])
    call(path, {"dashcards": layout, "parameters": params}, "PUT")
    return call(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=int, help="ID da fonte analítica no Metabase")
    args = parser.parse_args()
    session = api("", "session", {"username": getpass("Login local: "),
                                  "password": getpass("Senha local: ")})["id"]
    try:
        result = provision(session, args.database)
        print("Painel local http://127.0.0.1:3000/dashboard/" + str(result["id"]))
    finally:
        api(session, "session", method="DELETE")

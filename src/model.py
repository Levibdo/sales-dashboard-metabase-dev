"""Materialização incremental do modelo a partir de itens já aceitos."""

import argparse
import os
import sys
from datetime import date

import psycopg
from psycopg import sql

from .load import SQL, connect

COVERAGE = {
    "sample": (date(2025, 1, 1), date(2025, 4, 30)),
    "annual": (date(2025, 1, 1), date(2025, 12, 31)),
}


def _reader(db):
    role = db.execute("""
        SELECT rolcanlogin AND NOT (rolsuper OR rolcreatedb OR rolcreaterole OR
               rolreplication OR rolbypassrls OR EXISTS
               (SELECT FROM pg_auth_members m WHERE m.member = r.oid))
        FROM pg_roles r WHERE rolname = 'metabase_reader'
    """).fetchone()
    if role is None:
        password = os.environ.get("READER_PASSWORD")
        if not password or password == os.environ["ANALYTICS_PASSWORD"]:
            raise ValueError("Configure uma senha exclusiva para leitura.")
        verifier = db.pgconn.encrypt_password(password.encode(), b"metabase_reader",
                                              b"scram-sha-256").decode()
        db.execute(sql.SQL("CREATE ROLE metabase_reader LOGIN PASSWORD {}").format(
            sql.Literal(verifier)))
    elif not role[0]:
        raise ValueError("Papel de leitura incompatível.")
    db.execute((SQL / "030_reader.sql").read_text())
    unsafe = db.execute("""
        SELECT has_schema_privilege('metabase_reader','analytics','CREATE')
            OR has_table_privilege('metabase_reader','public.sales_items',
                                   'SELECT, INSERT, UPDATE, DELETE, TRUNCATE')
            OR EXISTS (
                SELECT FROM pg_class WHERE relnamespace = 'analytics'::regnamespace
                  AND relkind IN ('r','v','m','p')
                  AND has_table_privilege('metabase_reader',oid,
                                          'INSERT, UPDATE, DELETE, TRUNCATE, TRIGGER, REFERENCES')
            )
    """).fetchone()[0]
    if unsafe:
        raise ValueError("Permissões incompatíveis com leitura.")


def refresh(coverage, database="sales"):
    start, end = COVERAGE[coverage]
    with connect(database) as db:
        db.execute("LOCK TABLE public.sales_items IN SHARE ROW EXCLUSIVE MODE")
        db.execute((SQL / "010_dimensions.sql").read_text())
        if db.execute("""
            SELECT EXISTS (SELECT FROM public.sales_items WHERE order_date NOT BETWEEN %s AND %s)
                OR EXISTS (SELECT FROM analytics.dim_calendar WHERE day NOT BETWEEN %s AND %s)
        """, (start, end, start, end)).fetchone()[0]:
            raise ValueError("A cobertura não abrange a origem ou o calendário existente.")
        db.execute("""
            INSERT INTO analytics.dim_calendar (day)
            SELECT %s::date + offset_days FROM generate_series(0, %s::integer) AS offset_days
            ON CONFLICT (day) DO NOTHING
        """, (start, (end - start).days))
        db.execute((SQL / "020_refresh.sql").read_text())
        _reader(db)
        counts = db.execute("""
            SELECT count(*), count(DISTINCT order_id), coalesce(sum(quantity),0),
                   coalesce(sum(item_total),0.00) FROM analytics.v_items
        """).fetchone()
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Aplicar migrações e atualizar o modelo.")
    parser.add_argument("coverage", choices=COVERAGE)
    try:
        result = refresh(parser.parse_args().coverage)
    except ValueError as error:
        sys.exit(str(error))
    except psycopg.Error:
        sys.exit("Falha no modelo. Confira a carga prévia, a conexão e a integridade dos itens.")
    print("Itens, pedidos, unidades e faturamento:", *result)

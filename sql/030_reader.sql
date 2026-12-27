-- Privilégios explícitos. Objetos novos precisam de revisão antes da concessão.
GRANT USAGE ON SCHEMA analytics TO metabase_reader;
GRANT SELECT ON analytics.dim_category, analytics.dim_product, analytics.dim_calendar,
                analytics.fact_item, analytics.v_items, analytics.v_months TO metabase_reader;
ALTER ROLE metabase_reader SET default_transaction_read_only TO on;
ALTER ROLE metabase_reader SET search_path TO pg_catalog, analytics;

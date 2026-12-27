CREATE SCHEMA IF NOT EXISTS analytics;
REVOKE ALL ON SCHEMA analytics FROM PUBLIC;

CREATE TABLE IF NOT EXISTS analytics.dim_category (
    category_id text PRIMARY KEY CHECK (category_id <> ''),
    category_name text NOT NULL CHECK (category_name <> '')
);
CREATE TABLE IF NOT EXISTS analytics.dim_product (
    product_id text PRIMARY KEY CHECK (product_id <> ''),
    product_name text NOT NULL CHECK (product_name <> ''),
    category_id text NOT NULL REFERENCES analytics.dim_category(category_id)
);
CREATE TABLE IF NOT EXISTS analytics.dim_calendar (
    day date PRIMARY KEY,
    month_start date GENERATED ALWAYS AS (day - (extract(day FROM day)::int - 1)) STORED NOT NULL
);
CREATE TABLE IF NOT EXISTS analytics.fact_item (
    order_id text NOT NULL CHECK (order_id <> ''),
    item_id text NOT NULL CHECK (item_id <> ''),
    order_date date NOT NULL REFERENCES analytics.dim_calendar(day),
    product_id text NOT NULL REFERENCES analytics.dim_product(product_id),
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price BETWEEN 0 AND 9999999999.99),
    PRIMARY KEY (order_id, item_id)
);
CREATE INDEX IF NOT EXISTS product_category_idx ON analytics.dim_product(category_id);
CREATE INDEX IF NOT EXISTS calendar_month_idx ON analytics.dim_calendar(month_start);
CREATE INDEX IF NOT EXISTS item_date_idx ON analytics.fact_item(order_date);
CREATE INDEX IF NOT EXISTS item_product_idx ON analytics.fact_item(product_id);

CREATE OR REPLACE VIEW analytics.v_items AS
SELECT f.order_id, f.item_id, f.order_date, d.month_start,
       p.product_id, p.product_name, c.category_id, c.category_name,
       f.quantity, f.unit_price, f.quantity * f.unit_price AS item_total
FROM analytics.fact_item f
JOIN analytics.dim_calendar d ON d.day = f.order_date
JOIN analytics.dim_product p ON p.product_id = f.product_id
JOIN analytics.dim_category c ON c.category_id = p.category_id;

-- Uma linha por mês coberto, independentemente das vendas.
CREATE OR REPLACE VIEW analytics.v_months AS
SELECT DISTINCT month_start FROM analytics.dim_calendar;

-- Controle independente da amostra, sem views, dimensões ou SQL do painel.
WITH cases(id, first_day, last_day, products, categories) AS (
    VALUES ('all', DATE '2025-01-01', DATE '2025-04-30', NULL::text[], NULL::text[]),
           ('mixed', '2025-01-01', '2025-02-28', ARRAY['001','002','003'], ARRAY['01']),
           ('day', '2025-02-10', '2025-02-10', NULL, NULL),
           ('march', '2025-03-01', '2025-03-31', NULL, NULL),
           ('free', '2025-01-01', '2025-04-30', ARRAY['004'], NULL),
           ('empty', '2025-01-01', '2025-04-30', ARRAY['001'], ARRAY['02'])
), source AS (
    SELECT c.*, s.*, quantity * unit_price AS amount
    FROM cases c JOIN public.sales_items s
      ON (products IS NULL OR product_id = ANY(products))
     AND (categories IS NULL OR category_id = ANY(categories))
), visible AS (
    SELECT * FROM source WHERE order_date BETWEEN first_day AND last_day
), orders AS (
    SELECT id, order_id, sum(quantity) AS units, sum(amount) AS total
    FROM visible GROUP BY id, order_id
), months AS (
    SELECT c.*, m::date AS month,
           (m + interval '1 month - 1 day')::date AS last_date,
           coalesce(sum(amount), 0) AS full_amount,
           coalesce(sum(amount) FILTER (WHERE order_date BETWEEN c.first_day AND c.last_day), 0) AS amount
    FROM cases c CROSS JOIN generate_series(date '2025-01-01', date '2025-04-01', interval '1 month') m
    LEFT JOIN source s ON s.id = c.id AND date_trunc('month', s.order_date) = m
    GROUP BY c.id, c.first_day, c.last_day, c.products, c.categories, m
), series AS (
    SELECT *, lag(full_amount) OVER (PARTITION BY id ORDER BY month) AS base FROM months
), products AS (
    SELECT id, product_id, sum(amount) AS amount FROM visible GROUP BY id, product_id
), categories AS (
    SELECT id, category_id, sum(amount) AS amount FROM visible GROUP BY id, category_id
)
SELECT json_build_object(
    'id', c.id,
    'totals', (SELECT json_build_array(coalesce(sum(total),0), count(*),
                 coalesce(sum(units),0), round(avg(total),2)) FROM orders WHERE id=c.id),
    'months', ARRAY(SELECT json_build_array(to_char(month,'YYYY-MM'), amount,
                 CASE WHEN first_day <= month AND last_day >= last_date
                      THEN round(100*(amount-base)/nullif(base,0),2) END)
                 FROM series WHERE id=c.id AND month <= last_day AND last_date >= first_day
                 ORDER BY month),
    'products', ARRAY(SELECT json_build_array(product_id,amount) FROM products
                 WHERE id=c.id ORDER BY amount DESC, product_id),
    'categories', ARRAY(SELECT json_build_array(category_id,amount) FROM categories
                 WHERE id=c.id ORDER BY amount DESC, category_id)
) FROM cases c;

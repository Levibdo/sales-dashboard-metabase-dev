-- Inclui meses vazios entre as datas extremas do conjunto carregado.
WITH totals AS (
    SELECT date_trunc('month', order_date::timestamp) AS month,
           count(*) AS items, count(DISTINCT order_id) AS orders,
           sum(quantity) AS units, sum(quantity * unit_price) AS revenue
    FROM public.sales_items
    GROUP BY 1
), months AS (
    SELECT generate_series(min(month), max(month), interval '1 month') AS month
    FROM totals
)
SELECT month::date AS month, coalesce(items, 0) AS items,
       coalesce(orders, 0) AS orders, coalesce(units, 0) AS units,
       coalesce(revenue, 0.00) AS revenue
FROM months LEFT JOIN totals USING (month)
ORDER BY 1;

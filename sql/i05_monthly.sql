WITH selected AS (
    SELECT order_date, item_total
    FROM analytics.v_items
    WHERE true
    [[ AND product_id IN ({{products}}) ]]
    [[ AND category_id IN ({{categories}}) ]]
), visible AS (
    SELECT month_start, min(day) AS first_day, max(day) AS last_day,
           count(*) AS days
    FROM analytics.dim_calendar
    WHERE day <@ daterange(
        coalesce([[CAST({{start_date}} AS date),]] NULL::date),
        coalesce([[CAST({{end_date}} AS date),]] NULL::date),
        '[]'
    )
    GROUP BY month_start
), current_sales AS (
    SELECT v.month_start, v.days, coalesce(sum(s.item_total), 0.00) AS revenue
    FROM visible v
    LEFT JOIN selected s ON s.order_date BETWEEN v.first_day AND v.last_day
    GROUP BY v.month_start, v.days
), complete_months AS (
    -- A base pode estar fora do intervalo visível.
    SELECT month_start
    FROM analytics.dim_calendar
    GROUP BY month_start
    HAVING count(*) = (month_start + interval '1 month')::date - month_start
), previous_sales AS (
    SELECT m.month_start, sum(s.item_total) AS revenue
    FROM complete_months m
    JOIN selected s ON s.order_date >= m.month_start
                   AND s.order_date < m.month_start + interval '1 month'
    GROUP BY m.month_start
)
SELECT c.month_start, c.revenue,
       CASE WHEN c.days = (c.month_start + interval '1 month')::date - c.month_start
            THEN round(100 * (c.revenue - p.revenue) / nullif(p.revenue, 0), 2)
       END AS variation_pct
FROM current_sales c
LEFT JOIN previous_sales p ON p.month_start = c.month_start - interval '1 month'
ORDER BY c.month_start

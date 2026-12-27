SELECT category_id, max(category_name) AS category_name, sum(item_total) AS revenue
FROM analytics.v_items
WHERE order_date <@ daterange(
    coalesce([[CAST({{start_date}} AS date),]] NULL::date),
    coalesce([[CAST({{end_date}} AS date),]] NULL::date),
    '[]'
)
[[ AND product_id IN ({{products}}) ]]
[[ AND category_id IN ({{categories}}) ]]
GROUP BY category_id
ORDER BY revenue DESC, category_id

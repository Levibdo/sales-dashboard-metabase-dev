SELECT round(sum(item_total) / nullif(count(DISTINCT order_id), 0), 2) AS ticket
FROM analytics.v_items
WHERE order_date <@ daterange(
    coalesce([[CAST({{start_date}} AS date),]] NULL::date),
    coalesce([[CAST({{end_date}} AS date),]] NULL::date),
    '[]'
)
[[ AND product_id IN ({{products}}) ]]
[[ AND category_id IN ({{categories}}) ]]

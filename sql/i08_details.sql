SELECT order_date, order_id, item_id, product_id, product_name,
       category_name, quantity, unit_price, item_total
FROM analytics.v_items
WHERE order_date <@ daterange(
    coalesce([[CAST({{start_date}} AS date),]] NULL::date),
    coalesce([[CAST({{end_date}} AS date),]] NULL::date),
    '[]'
)
[[ AND product_id IN ({{products}}) ]]
[[ AND category_id IN ({{categories}}) ]]
ORDER BY order_date DESC, order_id, item_id

SELECT row_number() OVER (ORDER BY sum(item_total) DESC, product_id) AS position,
       product_id, max(product_name) AS product_name, sum(item_total) AS revenue
FROM analytics.v_items
WHERE order_date <@ daterange(
    coalesce([[CAST({{start_date}} AS date),]] NULL::date),
    coalesce([[CAST({{end_date}} AS date),]] NULL::date),
    '[]'
)
[[ AND product_id IN ({{products}}) ]]
[[ AND category_id IN ({{categories}}) ]]
GROUP BY product_id
ORDER BY position

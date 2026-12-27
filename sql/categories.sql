SELECT category_id, category_name, count(*) AS items,
       count(DISTINCT order_id) AS orders, sum(quantity) AS units,
       sum(quantity * unit_price) AS revenue
FROM public.sales_items
GROUP BY category_id, category_name
ORDER BY revenue DESC, category_id;

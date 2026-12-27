-- A origem do MVP só recebe novas chaves. Conferir integralmente após a cópia.
INSERT INTO analytics.dim_category (category_id, category_name)
SELECT DISTINCT category_id, category_name FROM public.sales_items
ON CONFLICT (category_id) DO NOTHING;

INSERT INTO analytics.dim_product (product_id, product_name, category_id)
SELECT DISTINCT product_id, product_name, category_id FROM public.sales_items
ON CONFLICT (product_id) DO NOTHING;

INSERT INTO analytics.fact_item
    (order_id, item_id, order_date, product_id, quantity, unit_price)
SELECT order_id, item_id, order_date, product_id, quantity, unit_price
FROM public.sales_items
ON CONFLICT (order_id, item_id) DO NOTHING;

-- Uma chave em cada lado e igualdade de todas as colunas de origem.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM public.sales_items s
        FULL JOIN analytics.v_items v USING (order_id, item_id)
        WHERE s.order_id IS NULL OR v.order_id IS NULL OR
              (s.order_date, s.product_id, s.product_name, s.category_id,
               s.category_name, s.quantity, s.unit_price)
              IS DISTINCT FROM
              (v.order_date, v.product_id, v.product_name, v.category_id,
               v.category_name, v.quantity, v.unit_price)
    ) OR (SELECT count(*) FROM public.sales_items) <>
         (SELECT count(*) FROM analytics.v_items) THEN
        RAISE EXCEPTION 'Divergência entre itens de origem e modelo analítico';
    END IF;
END $$;

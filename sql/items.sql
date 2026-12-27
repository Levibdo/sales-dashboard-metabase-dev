-- Tabela de entrada. Uma linha por item aceito.
CREATE TABLE IF NOT EXISTS public.sales_items (
    order_id text NOT NULL CHECK (order_id <> ''),
    item_id text NOT NULL CHECK (item_id <> ''),
    order_date date NOT NULL CHECK (order_date BETWEEN DATE '0001-01-01' AND DATE '9999-12-31'),
    product_id text NOT NULL CHECK (product_id <> ''),
    product_name text NOT NULL CHECK (product_name <> ''),
    category_id text NOT NULL CHECK (category_id <> ''),
    category_name text NOT NULL CHECK (category_name <> ''),
    quantity integer NOT NULL CHECK (quantity > 0),
    unit_price numeric(12,2) NOT NULL CHECK (unit_price BETWEEN 0 AND 9999999999.99),
    PRIMARY KEY (order_id, item_id)
);

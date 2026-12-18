-- Загрузка сырых CSV Olist в DuckDB.
-- Синтаксис запросов в sql/01–05 переносится в PostgreSQL почти без правок
-- (date_trunc, оконные функции, CTE); отличия отмечены в комментариях.
CREATE OR REPLACE TABLE orders    AS SELECT * FROM read_csv_auto('data/olist/olist_orders_dataset.csv');
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv_auto('data/olist/olist_customers_dataset.csv');
CREATE OR REPLACE TABLE items     AS SELECT * FROM read_csv_auto('data/olist/olist_order_items_dataset.csv');
CREATE OR REPLACE TABLE payments  AS SELECT * FROM read_csv_auto('data/olist/olist_order_payments_dataset.csv');
CREATE OR REPLACE TABLE reviews   AS SELECT * FROM read_csv_auto('data/olist/olist_order_reviews_dataset.csv');
CREATE OR REPLACE TABLE products  AS SELECT * FROM read_csv_auto('data/olist/olist_products_dataset.csv');
CREATE OR REPLACE TABLE category_tr AS SELECT * FROM read_csv_auto('data/olist/product_category_name_translation.csv');

-- Базовая витрина: один заказ = одна строка, покупатель по customer_unique_id
-- (customer_id в Olist уникален для каждого заказа, поэтому для когорт он не годится).
CREATE OR REPLACE TABLE fct_orders AS
WITH pay AS (
    SELECT order_id, SUM(payment_value) AS revenue
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    c.customer_unique_id                         AS user_id,
    o.order_status,
    o.order_purchase_timestamp                   AS purchased_at,
    o.order_approved_at                          AS approved_at,
    o.order_delivered_carrier_date               AS shipped_at,
    o.order_delivered_customer_date              AS delivered_at,
    o.order_estimated_delivery_date              AS estimated_at,
    COALESCE(p.revenue, 0)                       AS revenue
FROM orders o
JOIN customers c USING (customer_id)
LEFT JOIN pay p USING (order_id)
-- Края датасета неполные: до 2017-01 единичные заказы, после 2018-08 обрыв выгрузки.
WHERE o.order_purchase_timestamp >= '2017-01-01'
  AND o.order_purchase_timestamp <  '2018-09-01';

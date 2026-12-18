-- Когортный retention по месяцу первой покупки.
-- Retention месяца N = доля покупателей когорты, сделавших заказ в месяце N после первого.
WITH ordered AS (
    SELECT
        user_id,
        purchased_at,
        ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY purchased_at, order_id) AS order_n
    FROM fct_orders
    WHERE order_status NOT IN ('canceled', 'unavailable')
),
first_order AS (
    SELECT user_id, date_trunc('month', purchased_at) AS cohort_month
    FROM ordered
    WHERE order_n = 1
),
activity AS (
    SELECT DISTINCT
        f.user_id,
        f.cohort_month,
        -- PostgreSQL: (EXTRACT(YEAR FROM age(...))*12 + EXTRACT(MONTH FROM age(...)))
        date_diff('month', f.cohort_month, date_trunc('month', o.purchased_at)) AS month_n
    FROM first_order f
    JOIN ordered o USING (user_id)
),
cohort_size AS (
    SELECT cohort_month, COUNT(*) AS users
    FROM first_order
    GROUP BY cohort_month
)
SELECT
    a.cohort_month,
    s.users                                   AS cohort_users,
    a.month_n,
    COUNT(DISTINCT a.user_id)                 AS active_users,
    ROUND(COUNT(DISTINCT a.user_id) * 1.0 / s.users, 4) AS retention
FROM activity a
JOIN cohort_size s USING (cohort_month)
GROUP BY a.cohort_month, s.users, a.month_n
ORDER BY a.cohort_month, a.month_n;

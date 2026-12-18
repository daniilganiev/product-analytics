-- Накопительный LTV (выручка на покупателя когорты) по месяцам жизни,
-- плюс ARPU и средний чек по календарным месяцам.
-- LTV считается по выручке (GMV), без маржи: маржинальности в датасете нет.
WITH base AS (
    SELECT
        user_id,
        revenue,
        date_trunc('month', purchased_at) AS order_month,
        MIN(date_trunc('month', purchased_at)) OVER (PARTITION BY user_id) AS cohort_month
    FROM fct_orders
    WHERE order_status NOT IN ('canceled', 'unavailable')
),
cohort_size AS (
    SELECT cohort_month, COUNT(DISTINCT user_id) AS users FROM base GROUP BY 1
),
rev_by_month AS (
    SELECT cohort_month, date_diff('month', cohort_month, order_month) AS month_n, SUM(revenue) AS rev
    FROM base GROUP BY 1, 2
)
SELECT
    r.cohort_month,
    s.users AS cohort_users,
    r.month_n,
    ROUND(r.rev, 2) AS revenue,
    -- rolling sum: накопленная выручка когорты к месяцу N
    ROUND(SUM(r.rev) OVER (PARTITION BY r.cohort_month ORDER BY r.month_n
                           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) / s.users, 2) AS cum_ltv
FROM rev_by_month r
JOIN cohort_size s USING (cohort_month)
ORDER BY r.cohort_month, r.month_n;

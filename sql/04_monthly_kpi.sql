-- Помесячные KPI: заказы, покупатели, выручка, ARPU, средний чек, доля новых,
-- изменение выручки к прошлому месяцу (LAG) и скользящая сумма за 3 месяца.
WITH m AS (
    SELECT
        date_trunc('month', purchased_at) AS month,
        COUNT(*)                          AS orders,
        COUNT(DISTINCT user_id)           AS buyers,
        SUM(revenue)                      AS revenue
    FROM fct_orders
    WHERE order_status NOT IN ('canceled', 'unavailable')
    GROUP BY 1
),
first_month AS (
    SELECT user_id, MIN(date_trunc('month', purchased_at)) AS month
    FROM fct_orders
    WHERE order_status NOT IN ('canceled', 'unavailable')
    GROUP BY 1
),
new_buyers AS (SELECT month, COUNT(*) AS new_buyers FROM first_month GROUP BY 1)
SELECT
    m.month,
    m.orders,
    m.buyers,
    n.new_buyers,
    ROUND(n.new_buyers * 1.0 / m.buyers, 4)                    AS new_share,
    ROUND(m.revenue, 0)                                        AS revenue,
    ROUND(m.revenue / m.buyers, 2)                             AS arpu,
    ROUND(m.revenue / m.orders, 2)                             AS aov,
    ROUND(m.revenue / LAG(m.revenue) OVER (ORDER BY m.month) - 1, 4) AS revenue_mom,
    ROUND(SUM(m.revenue) OVER (ORDER BY m.month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 0) AS revenue_rolling_3m
FROM m
JOIN new_buyers n USING (month)
ORDER BY m.month;

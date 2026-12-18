-- Воронка исполнения заказа: оформлен → оплачен → передан в доставку → доставлен →
-- оставил отзыв 4–5 → вернулся за повторной покупкой.
-- Olist не отдаёт события сайта (просмотры, корзина), поэтому воронка — пост-покупочная.
WITH r AS (
    SELECT order_id, MAX(review_score) AS score
    FROM reviews
    GROUP BY order_id
),
repeat_flag AS (
    SELECT
        order_id,
        LEAD(purchased_at) OVER (PARTITION BY user_id ORDER BY purchased_at, order_id) IS NOT NULL AS has_next_order
    FROM fct_orders
),
steps AS (
    SELECT
        COUNT(*)                                                        AS s1_created,
        COUNT(*) FILTER (WHERE approved_at  IS NOT NULL)                AS s2_paid,
        COUNT(*) FILTER (WHERE shipped_at   IS NOT NULL)                AS s3_shipped,
        COUNT(*) FILTER (WHERE delivered_at IS NOT NULL)                AS s4_delivered,
        COUNT(*) FILTER (WHERE delivered_at IS NOT NULL AND r.score >= 4) AS s5_happy,
        COUNT(*) FILTER (WHERE delivered_at IS NOT NULL AND r.score >= 4 AND rf.has_next_order) AS s6_repeat
    FROM fct_orders f
    LEFT JOIN r  USING (order_id)
    LEFT JOIN repeat_flag rf USING (order_id)
)
SELECT step, orders,
       ROUND(orders * 1.0 / FIRST_VALUE(orders) OVER (ORDER BY step_n), 4) AS conv_from_start,
       ROUND(orders * 1.0 / LAG(orders) OVER (ORDER BY step_n), 4)         AS conv_from_prev
FROM (
    SELECT 1 AS step_n, '1. Заказ оформлен'      AS step, s1_created   AS orders FROM steps UNION ALL
    SELECT 2, '2. Оплата подтверждена',               s2_paid      FROM steps UNION ALL
    SELECT 3, '3. Передан в доставку',                s3_shipped   FROM steps UNION ALL
    SELECT 4, '4. Доставлен',                         s4_delivered FROM steps UNION ALL
    SELECT 5, '5. Отзыв 4–5 звёзд',                   s5_happy     FROM steps UNION ALL
    SELECT 6, '6. Повторная покупка',                 s6_repeat    FROM steps
) t
ORDER BY step_n;

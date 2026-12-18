-- Гипотеза для продукта: опоздание доставки бьёт по оценке и по повторным покупкам.
-- Сравниваем доставленные заказы по опозданию относительно обещанной даты.
WITH r AS (
    SELECT order_id, MAX(review_score) AS score FROM reviews GROUP BY order_id
),
d AS (
    SELECT
        f.order_id,
        f.user_id,
        r.score,
        date_diff('day', f.estimated_at, f.delivered_at) AS days_late,
        LEAD(f.purchased_at) OVER (PARTITION BY f.user_id ORDER BY f.purchased_at, f.order_id) IS NOT NULL AS came_back
    FROM fct_orders f
    LEFT JOIN r USING (order_id)
    WHERE f.delivered_at IS NOT NULL
)
SELECT
    CASE
        WHEN days_late <= -7 THEN '1. Раньше срока на 7+ дней'
        WHEN days_late <= 0  THEN '2. В срок'
        WHEN days_late <= 7  THEN '3. Опоздание 1–7 дней'
        ELSE                      '4. Опоздание 8+ дней'
    END                                         AS delivery_bucket,
    COUNT(*)                                    AS orders,
    ROUND(AVG(score), 2)                        AS avg_score,
    ROUND(AVG(CASE WHEN score <= 2 THEN 1.0 ELSE 0 END), 4) AS share_bad_reviews,
    ROUND(AVG(CASE WHEN came_back THEN 1.0 ELSE 0 END), 4)  AS repeat_rate
FROM d
GROUP BY 1
ORDER BY 1;

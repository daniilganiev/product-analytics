"""Exports BI-ready CSV files for Yandex DataLens into datalens/."""
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "datalens"

ORDERS = """
WITH r AS (SELECT order_id, MAX(review_score) AS review_score FROM reviews GROUP BY order_id),
cat AS (
    SELECT i.order_id,
           ANY_VALUE(COALESCE(t.product_category_name_english, p.product_category_name, 'unknown')) AS category,
           COUNT(*) AS items
    FROM items i
    LEFT JOIN products p USING (product_id)
    LEFT JOIN category_tr t USING (product_category_name)
    GROUP BY i.order_id
),
base AS (
    SELECT f.*,
           c.customer_state AS state,
           ROW_NUMBER() OVER (PARTITION BY f.user_id ORDER BY f.purchased_at, f.order_id) AS order_n,
           MIN(date_trunc('month', f.purchased_at)) OVER (PARTITION BY f.user_id) AS cohort_month
    FROM fct_orders f
    JOIN orders o USING (order_id)
    JOIN customers c ON c.customer_id = o.customer_id
)
SELECT
    b.order_id,
    b.user_id,
    CAST(b.purchased_at AS DATE)                                     AS order_date,
    CAST(date_trunc('month', b.purchased_at) AS DATE)                AS order_month,
    CAST(b.cohort_month AS DATE)                                     AS cohort_month,
    date_diff('month', b.cohort_month, date_trunc('month', b.purchased_at)) AS months_since_first,
    b.order_n,
    CASE WHEN b.order_n = 1 THEN 'new' ELSE 'repeat' END             AS buyer_type,
    b.order_status,
    ROUND(b.revenue, 2)                                              AS revenue,
    b.state,
    COALESCE(cat.category, 'unknown')                                AS category,
    COALESCE(cat.items, 0)                                           AS items,
    CASE WHEN b.approved_at  IS NOT NULL THEN 1 ELSE 0 END           AS is_paid,
    CASE WHEN b.shipped_at   IS NOT NULL THEN 1 ELSE 0 END           AS is_shipped,
    CASE WHEN b.delivered_at IS NOT NULL THEN 1 ELSE 0 END           AS is_delivered,
    date_diff('day', b.estimated_at, b.delivered_at)                 AS days_late,
    CASE
        WHEN b.delivered_at IS NULL THEN 'not delivered'
        WHEN date_diff('day', b.estimated_at, b.delivered_at) <= 0 THEN 'on time'
        WHEN date_diff('day', b.estimated_at, b.delivered_at) <= 7 THEN 'late 1-7 days'
        ELSE 'late 8+ days'
    END                                                              AS delivery_status,
    r.review_score,
    CASE WHEN r.review_score <= 2 THEN 1 ELSE 0 END                  AS is_bad_review
FROM base b
LEFT JOIN r USING (order_id)
LEFT JOIN cat USING (order_id)
ORDER BY order_date
"""


def main() -> None:
    con = duckdb.connect()
    con.execute(f"SET file_search_path='{ROOT}'")
    con.execute((ROOT / "sql" / "00_load.sql").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    con.execute(f"COPY ({ORDERS}) TO '{OUT / 'orders.csv'}' (HEADER, DELIMITER ',')")
    con.execute(f"""COPY (SELECT * FROM read_csv_auto('{ROOT / 'reports' / '01_cohort_retention.csv'}'))
                   TO '{OUT / 'cohort_retention.csv'}' (HEADER, DELIMITER ',')""")
    con.execute(f"""COPY (
        WITH raw AS (
            SELECT *, row_number() OVER () AS rn
            FROM read_csv_auto('{ROOT / 'data' / 'ab' / 'ab_data.csv'}')
        )
        SELECT CAST(timestamp AS DATE) AS day, "group", landing_page, converted
        FROM raw
        WHERE ("group" = 'control' AND landing_page = 'old_page')
           OR ("group" = 'treatment' AND landing_page = 'new_page')
        QUALIFY row_number() OVER (PARTITION BY user_id ORDER BY rn) = 1  -- same dedup as ab/ab_test.py
        ORDER BY rn
    ) TO '{OUT / 'ab_test.csv'}' (HEADER, DELIMITER ',')""")
    con.execute(f"""COPY (SELECT * FROM read_csv_auto('{ROOT / 'reports' / '02_order_funnel.csv'}'))
                   TO '{OUT / 'funnel.csv'}' (HEADER, DELIMITER ',')""")
    for f in sorted(OUT.glob("*.csv")):
        n = con.execute(f"SELECT COUNT(*) FROM read_csv_auto('{f}')").fetchone()[0]
        print(f"{f.name}: {n} строк, {f.stat().st_size/1e6:.1f} МБ")


if __name__ == "__main__":
    main()

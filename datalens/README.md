# BI-слой для Yandex DataLens

Выгрузки из DuckDB для дашборда в Yandex DataLens. Пересобираются скриптом `python scripts/export_datalens.py`
(нужны данные из `scripts/download_data.sh` и витрина из `sql/00_load.sql`).

## Данные

| Файл | Гранулярность | Строк | Поля |
|---|---|---|---|
| `orders.csv` | заказ | 99 092 | `order_date`, `order_month`, `cohort_month`, `months_since_first`, `order_n`, `buyer_type` (new / repeat), `order_status`, `revenue`, `state`, `category`, `items`, флаги `is_paid` / `is_shipped` / `is_delivered`, `days_late`, `delivery_status`, `review_score`, `is_bad_review` |
| `cohort_retention.csv` | когорта × месяц жизни | 207 | `cohort_month`, `cohort_users`, `month_n`, `active_users`, `retention` — результат `sql/01_cohort_retention.sql` |
| `funnel.csv` | шаг воронки | 6 | `step`, `orders`, `conv_from_start`, `conv_from_prev` — результат `sql/02_order_funnel.sql` |
| `ab_test.csv` | пользователь | 290 584 | `day`, `group`, `landing_page`, `converted` — очищенные данные A/B-теста (см. `ab/memo.md`) |

Покупатель — `customer_unique_id` из Olist; `revenue` — стоимость товаров и доставки (GMV), маржи в данных нет.

## Метрики (вычисляемые поля)

| Метрика | Формула DataLens |
|---|---|
| Заказы | `COUNTD([order_id])` |
| Покупатели | `COUNTD([user_id])` |
| Выручка | `SUM([revenue])` |
| ARPU | `SUM([revenue]) / COUNTD([user_id])` |
| Средний чек | `SUM([revenue]) / COUNTD([order_id])` |
| Доля повторных заказов | `SUM(IF [buyer_type] = "repeat" THEN 1 ELSE 0 END) / COUNT([order_id])` |
| Доля плохих отзывов (1–2★) | `SUM([is_bad_review]) / COUNT([review_score])` |
| Доля доставленных | `AVG([is_delivered])` |
| Конверсия A/B | `AVG([converted])` |

## Структура дашборда

Селекторы: период (`order_date`), штат, категория.

1. **Обзор** — KPI (заказы, покупатели, выручка, ARPU), выручка по месяцам, ARPU и средний чек,
   доля новых и повторных заказов, топ-10 категорий по выручке.
2. **Удержание** — тепловая карта когортного retention (месяцы 1–12), воронка заказа.
3. **Гипотезы и A/B** — доля плохих отзывов по статусу доставки; конверсия A/B по дням в разрезе групп;
   вывод теста: lift −1,3 %, p = 0,19, решение не выкатывать.

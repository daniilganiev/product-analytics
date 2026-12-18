# Продуктовая аналитика e-commerce: Olist + A/B-тест

Пет-проект по продуктовой аналитике на публичных данных. Два блока:

1. **Анализ маркетплейса Olist** (≈99 тыс. заказов, 96 тыс. покупателей, 2017–2018): когортный retention,
   воронка заказа, накопительный LTV, ARPU, проверка гипотезы «опоздание доставки → плохие отзывы».
2. **Разбор A/B-теста посадочной страницы** (290 тыс. пользователей): очистка, SRM, MDE и мощность,
   z-тест, доверительные интервалы, бутстрэп, сегменты с поправкой на множественные сравнения
   и меморандум с решением.

Дашборд: **[daniilganiev.github.io/product-analytics](https://daniilganiev.github.io/product-analytics/)** (исходник: [`reports/dashboard.html`](reports/dashboard.html)).

## Главные выводы

| Что | Цифра | Что это значит |
|---|---|---|
| Retention первого месяца | ~0,5 % | Покупатели почти не возвращаются, рост держится на привлечении |
| Повторная покупка у довольных клиентов | 3,4 % | Главная точка роста — механики возврата |
| LTV за 12 месяцев | +1–3 % к первому чеку | Окупаемость привлечения считать по первому заказу |
| Плохие отзывы (1–2★) при опоздании | 61 % против 9 % в срок | Сильная связь (χ², p < 0,001); причинность проверять A/B-тестом |
| A/B новой страницы | lift −1,3 %, p = 0,19, MDE 2,8 % | Не выкатывать ([меморандум](ab/memo.md)) |

![Retention](reports/charts/cohort_retention.png)
![Воронка](reports/charts/order_funnel.png)
![Доставка и отзывы](reports/charts/delivery_vs_review.png)
![A/B](reports/charts/ab_ci.png)

## Что внутри

```
sql/
  00_load.sql               загрузка CSV и витрина fct_orders (покупатель = customer_unique_id)
  01_cohort_retention.sql   когорты по месяцу первой покупки (ROW_NUMBER, date_diff)
  02_order_funnel.sql       воронка заказа (FILTER, LEAD, FIRST_VALUE, LAG)
  03_ltv_arpu.sql           накопительный LTV когорт (MIN OVER, rolling SUM OVER)
  04_monthly_kpi.sql        выручка, ARPU, средний чек, доля новых, MoM (LAG), скользящая сумма за 3 мес.
  05_delivery_vs_review.sql опоздание доставки против оценки и повторных покупок
ab/
  ab_test.py                весь разбор A/B-теста
  memo.md                   меморандум с решением
scripts/
  download_data.sh          скачать данные
  run_sql.py                прогнать SQL в DuckDB → reports/*.csv
  build_dashboard.py        графики и reports/dashboard.html
```

SQL написан для DuckDB, но использует стандартные CTE и оконные функции и переносится в PostgreSQL почти
без правок (отличается только `date_diff`, в файле есть комментарий с аналогом).

## Как запустить

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
./scripts/download_data.sh
python scripts/run_sql.py
python ab/ab_test.py
python scripts/build_dashboard.py
```

## Ограничения

- В Olist нет событий сайта (просмотры, корзина), поэтому воронка пост-покупочная: от оформления до повторной покупки.
- LTV считается по выручке (GMV), маржи в данных нет.
- Связь доставки и отзывов — корреляция: опаздывают чаще дальние регионы и крупные товары. Повторные покупки
  по корзинам доставки не сравниваются честно: у поздних заказов меньше времени, чтобы вернуться.
- A/B-датасет учебный, в нём одна метрика (конверсия) и нет выручки для guardrail-метрик.

## Данные

- Olist: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0.
- A/B-тест: учебный датасет Udacity «Analyze A/B Test Results» (`ab_data.csv`, `countries.csv`).

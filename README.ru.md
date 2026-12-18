# Продуктовая аналитика: кейс e-commerce

[English](README.md) · **Русский**

[![Кейс по продуктовой аналитике: retention первого месяца 0,48 %](docs/cover.ru.png)](https://daniilganiev.github.io/product-analytics/reports/dashboard.ru.html)

[![Dashboard](https://img.shields.io/badge/дашборд-онлайн-7d8bff)](https://daniilganiev.github.io/product-analytics/reports/dashboard.ru.html)

Пет-проект по продуктовой аналитике на публичных данных. Два блока:

1. **Анализ маркетплейса Olist** (≈99 тыс. заказов, 96 тыс. покупателей, Бразилия, 2017–2018): когортный retention,
   воронка заказа, накопительный LTV, ARPU, проверка гипотезы «опоздание доставки → плохие отзывы».
2. **Разбор A/B-теста посадочной страницы** (290 тыс. пользователей): очистка, SRM, MDE и мощность,
   z-тест, доверительные интервалы, бутстрэп, сегменты с поправкой на множественные сравнения
   и меморандум с решением.

📊 **Дашборд:** [daniilganiev.github.io/product-analytics/reports/dashboard.ru.html](https://daniilganiev.github.io/product-analytics/reports/dashboard.ru.html)

- **DataLens:** выгрузки CSV, формулы метрик и структура дашборда для Yandex DataLens — в [`datalens/`](datalens/README.md).

## Главные выводы

| Вопрос | Результат | Что это значит |
|---|---|---|
| Возвращаются ли покупатели? | Retention первого месяца ≈ **0,5 %** | Рост держится только на привлечении; главная точка роста — повторные покупки |
| Где течёт воронка? | Повторно покупают лишь **3,4 %** довольных клиентов | Операционка в порядке (доставлено 97 %), провал в удержании |
| Сколько стоит покупатель? | LTV за 12 месяцев **+1–3 %** к первому чеку | Окупаемость привлечения считать по первому заказу |
| Вредит ли опоздание доставки? | Отзывов 1–2★ **61 %** при опоздании против **9 %** в срок (χ², p < 0,001) | Сильная связь; причинность проверять экспериментом |
| Выкатывать новую страницу? | Lift **−1,3 %**, p = 0,19, MDE 2,8 % | **Нет.** См. [меморандум](ab/memo.md) |

## Дашборд

Интерактивный: подсказки при наведении, переключатель RU/EN. [Открыть дашборд](https://daniilganiev.github.io/product-analytics/reports/dashboard.ru.html). Клик по скриншоту открывает эту вкладку.

**Обзор:** выручка, ARPU и средний чек по месяцам

[![Вкладка «Обзор»](docs/screens/ru/overview.png)](https://daniilganiev.github.io/product-analytics/reports/dashboard.ru.html#overview)

**Удержание:** тепловая карта когорт, воронка заказа, накопительный LTV

[![Вкладка «Удержание»](docs/screens/ru/retention.png)](https://daniilganiev.github.io/product-analytics/reports/dashboard.ru.html#retention)

**Гипотезы и A/B:** опоздание доставки и отзывы, конверсия по дням, доверительные интервалы, решение

[![Вкладка «Гипотезы и A/B»](docs/screens/ru/ab.png)](https://daniilganiev.github.io/product-analytics/reports/dashboard.ru.html#ab)

## Что внутри

```
sql/
  00_load.sql               загрузка CSV и витрина fct_orders (покупатель = customer_unique_id)
  01_cohort_retention.sql   когорты по месяцу первой покупки (ROW_NUMBER, date_diff)
  02_order_funnel.sql       воронка заказа (FILTER, LEAD, FIRST_VALUE, LAG)
  03_ltv_arpu.sql           накопительный LTV когорт (MIN OVER, накопительный SUM OVER)
  04_monthly_kpi.sql        выручка, ARPU, средний чек, доля новых, MoM (LAG), скользящая сумма за 3 мес.
  05_delivery_vs_review.sql опоздание доставки против оценки и повторных покупок
ab/
  ab_test.py                весь разбор A/B-теста
  memo.md                   меморандум с решением
scripts/
  download_data.sh          скачать данные
  run_sql.py                прогнать SQL в DuckDB → reports/*.csv
  build_dashboard.py        PNG-графики и интерактивные дашборды (EN и RU)
  dashboard_template.html   вёрстка, стили и код графиков дашборда
  export_datalens.py        выгрузки CSV для Yandex DataLens → datalens/
  cover.html                обложка репозитория (рендер 1280×640)
reports/                    результаты запросов, графики, дашборды
docs/                       обложка и скриншоты дашборда для README
```

SQL написан для DuckDB на стандартных CTE и оконных функциях и переносится в PostgreSQL почти без правок
(отличается только `date_diff`, аналог указан в комментарии).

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

- В Olist нет событий сайта (просмотры, корзина), поэтому воронка пост-покупочная.
- LTV считается по выручке (GMV), маржи в данных нет.
- Связь доставки и отзывов — корреляция: опаздывают чаще дальние регионы и крупные товары.
- A/B-датасет учебный: одна метрика (конверсия), нет выручки для guardrail-метрик.

## Данные

- Olist: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0.
- A/B-тест: учебный датасет Udacity «Analyze A/B Test Results».

Сырые данные в репозитории не хранятся, их скачивает `scripts/download_data.sh`. Готовые выгрузки CSV для BI лежат в [`datalens/`](datalens/README.md).

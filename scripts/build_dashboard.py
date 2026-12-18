"""Builds charts from reports/*.csv and static dashboards in English and Russian.

Outputs:
  reports/charts/en/*.png, reports/charts/ru/*.png
  reports/dashboard.html (EN), reports/dashboard.ru.html (RU) from scripts/dashboard_template.html
"""
from pathlib import Path
import base64
import io
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "reports"

# Palette: validated default data-viz slots (light surface)
INK, INK2, GRID = "#191919", "#666666", "#e6e8ec"
BLUE, ORANGE, NEUTRAL = "#257de0", "#f47230", "#b4bac4"
BLUES = LinearSegmentedColormap.from_list("blues", ["#f2f7fd", "#9cc3f0", "#257de0", "#0d3f7a"])

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 150, "figure.facecolor": "white",
    "font.family": "DejaVu Sans", "font.size": 10,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "axes.titlesize": 13,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 14,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.axisbelow": True,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 0, "ytick.major.size": 0,
    "legend.frameon": False, "text.color": INK,
})

T = {
    "en": {
        "ret_title": "Cohort retention: almost nobody comes back",
        "ret_sub": "% of cohort buyers who ordered again N months after the first purchase",
        "ret_x": "Months since first purchase", "ret_y": "First-purchase cohort",
        "fun_title": "Order funnel: operations are fine, repeat purchase is the gap",
        "fun_steps": ["Order placed", "Payment approved", "Shipped", "Delivered",
                      "Review 4–5★", "Repeat purchase"],
        "ltv_title": "Cumulative LTV barely grows after the first order",
        "ltv_x": "Months since first purchase", "ltv_y": "Cumulative revenue per buyer, R$",
        "ltv_leg": "Cohort",
        "kpi_title": "Revenue grows with new buyers; ARPU stays flat",
        "kpi_rev": "Revenue, R$ M", "kpi_arpu": "ARPU, R$",
        "del_title": "Late delivery multiplies bad reviews",
        "del_sub": "Share of 1–2★ reviews by delivery vs promised date",
        "del_b": ["7+ days early", "On time", "1–7 days late", "8+ days late"],
        "ab_day_title": "Daily conversion: groups move together, no novelty effect",
        "ab_ctrl": "Control (old page)", "ab_trt": "Treatment (new page)", "ab_y": "Conversion",
        "ab_ci_title": "Treatment − control, 95% CI: every interval crosses zero",
        "ab_ci_x": "Difference in conversion, percentage points", "ab_all": "All users",
    },
    "ru": {
        "ret_title": "Когортный retention: почти никто не возвращается",
        "ret_sub": "% покупателей когорты, сделавших заказ через N месяцев после первого",
        "ret_x": "Месяцев после первой покупки", "ret_y": "Когорта первой покупки",
        "fun_title": "Воронка заказа: операционка в порядке, провал на повторной покупке",
        "fun_steps": ["Заказ оформлен", "Оплата подтверждена", "Передан в доставку",
                      "Доставлен", "Отзыв 4–5★", "Повторная покупка"],
        "ltv_title": "Накопительный LTV почти не растёт после первого заказа",
        "ltv_x": "Месяцев после первой покупки", "ltv_y": "Выручка на покупателя, R$",
        "ltv_leg": "Когорта",
        "kpi_title": "Выручка растёт за счёт новых покупателей, ARPU стоит",
        "kpi_rev": "Выручка, млн R$", "kpi_arpu": "ARPU, R$",
        "del_title": "Опоздание доставки в разы повышает долю плохих отзывов",
        "del_sub": "Доля отзывов 1–2★ в зависимости от даты доставки относительно обещанной",
        "del_b": ["Раньше на 7+ дней", "В срок", "Опоздание 1–7 дней", "Опоздание 8+ дней"],
        "ab_day_title": "Конверсия по дням: группы идут вровень, эффекта новизны нет",
        "ab_ctrl": "Control (старая)", "ab_trt": "Treatment (новая)", "ab_y": "Конверсия",
        "ab_ci_title": "Treatment − control, 95% ДИ: все интервалы пересекают ноль",
        "ab_ci_x": "Разница конверсий, п.п.", "ab_all": "Все",
    },
}


def titled(ax, title, sub):
    ax.set_title(title, pad=26)
    ax.text(0, 1.02, sub, transform=ax.transAxes, color=INK2, fontsize=9.5, va="bottom")


class Builder:
    def __init__(self, lang: str):
        self.lang, self.t = lang, T[lang]
        self.dir = REP / "charts" / lang
        self.dir.mkdir(parents=True, exist_ok=True)
        self.b64 = {}

    def save(self, fig, name):
        fig.tight_layout()
        fig.savefig(self.dir / f"{name}.png", bbox_inches="tight", pad_inches=0.25)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.25)
        plt.close(fig)
        self.b64[name] = base64.b64encode(buf.getvalue()).decode()

    def retention(self):
        df = pd.read_csv(REP / "01_cohort_retention.csv", parse_dates=["cohort_month"])
        df = df[(df.month_n >= 1) & (df.month_n <= 12)]
        pv = df.pivot(index="cohort_month", columns="month_n", values="retention") * 100
        fig, ax = plt.subplots(figsize=(10, 6.2))
        ax.grid(False)
        im = ax.imshow(pv.values, cmap=BLUES, aspect="auto", vmin=0, vmax=0.8)
        ax.set_xticks(range(len(pv.columns)), pv.columns)
        ax.set_yticks(range(len(pv.index)), [d.strftime("%Y-%m") for d in pv.index])
        for i in range(pv.shape[0]):
            for j in range(pv.shape[1]):
                v = pv.values[i, j]
                if not np.isnan(v):
                    ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=7.5,
                            color="white" if v > 0.5 else INK)
        ax.set_xlabel(self.t["ret_x"])
        ax.set_ylabel(self.t["ret_y"])
        titled(ax, self.t["ret_title"], self.t["ret_sub"])
        cb = fig.colorbar(im, ax=ax, shrink=0.7, pad=0.02, format="%.1f%%")
        cb.outline.set_visible(False)
        self.save(fig, "cohort_retention")

    def funnel(self):
        df = pd.read_csv(REP / "02_order_funnel.csv")
        steps = self.t["fun_steps"]
        fig, ax = plt.subplots(figsize=(10, 4.4))
        ax.grid(axis="x")
        ax.grid(axis="y", visible=False)
        colors = [BLUE] * 5 + [ORANGE]
        y = np.arange(len(df))[::-1]
        ax.barh(y, df.orders, color=colors, height=0.62)
        for yi, o, c in zip(y, df.orders, df.conv_from_start):
            ax.text(o + 1200, yi, f"{o:,}".replace(",", " ") + f"  ·  {c:.1%}", va="center",
                    fontsize=9.5, color=INK)
        ax.set_yticks(y, steps)
        ax.set_xlim(0, df.orders.max() * 1.32)
        ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v/1000:.0f}k"))
        ax.set_title(self.t["fun_title"])
        self.save(fig, "order_funnel")

    def ltv(self):
        df = pd.read_csv(REP / "03_ltv_arpu.csv", parse_dates=["cohort_month"])
        picks = [m for m in sorted(df.cohort_month.unique())
                 if pd.Timestamp(m).month in (1, 4, 7, 10) and pd.Timestamp(m) <= pd.Timestamp("2018-01-01")]
        shades = BLUES(np.linspace(0.95, 0.35, len(picks)))
        fig, ax = plt.subplots(figsize=(10, 4.6))
        for cm, col in zip(picks, shades):
            g = df[df.cohort_month == cm].sort_values("month_n")
            ax.plot(g.month_n, g.cum_ltv, color=col, lw=2)
            ax.text(g.month_n.iloc[-1] + 0.2, g.cum_ltv.iloc[-1],
                    pd.Timestamp(cm).strftime("%Y-%m"), va="center", fontsize=8.5, color=INK2)
        ax.set_xlabel(self.t["ltv_x"])
        ax.set_ylabel(self.t["ltv_y"])
        ax.set_ylim(140, 200)
        ax.xaxis.set_major_locator(mtick.MultipleLocator(2))
        ax.set_xlim(-0.3, df.month_n.max() + 2)
        ax.set_title(self.t["ltv_title"])
        self.save(fig, "ltv_curves")

    def kpi(self):
        df = pd.read_csv(REP / "04_monthly_kpi.csv", parse_dates=["month"])
        fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True,
                                     gridspec_kw={"height_ratios": [3, 2]})
        a1.bar(df.month, df.revenue / 1e6, width=22, color=BLUE)
        a1.set_ylabel(self.t["kpi_rev"])
        a1.set_title(self.t["kpi_title"])
        a2.plot(df.month, df.arpu, color=BLUE, lw=2, marker="o", ms=4)
        a2.set_ylabel(self.t["kpi_arpu"])
        a2.set_ylim(0, df.arpu.max() * 1.25)
        a2.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y-%m"))
        plt.setp(a2.get_xticklabels(), rotation=0, fontsize=8.5)
        self.save(fig, "monthly_kpi")
        return df

    def delivery(self):
        df = pd.read_csv(REP / "05_delivery_vs_review.csv")
        fig, ax = plt.subplots(figsize=(10, 4.4))
        vals = df.share_bad_reviews * 100
        labels = [f"{b}\nn = {n:,}".replace(",", " ") for b, n in zip(self.t["del_b"], df.orders)]
        ax.bar(labels, vals, color=[NEUTRAL, NEUTRAL, ORANGE, ORANGE], width=0.6)
        for x, (v, n) in enumerate(zip(vals, df.orders)):
            ax.text(x, v + 1.5, f"{v:.0f}%", ha="center", fontsize=11, fontweight="bold")
        ax.set_ylim(0, 90)
        ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
        titled(ax, self.t["del_title"], self.t["del_sub"])
        self.save(fig, "delivery_vs_review")
        on, late = df.iloc[:2], df.iloc[2:]
        bad_on = (on.orders * on.share_bad_reviews).sum()
        bad_late = (late.orders * late.share_bad_reviews).sum()
        table = [[bad_on, on.orders.sum() - bad_on], [bad_late, late.orders.sum() - bad_late]]
        chi2, p, _, _ = stats.chi2_contingency(table)
        test = {"bad_share_on_time": round(bad_on / on.orders.sum(), 4),
                "bad_share_late": round(bad_late / late.orders.sum(), 4),
                "chi2": round(float(chi2), 1), "p_value": float(p)}
        (REP / "delivery_test.json").write_text(json.dumps(test, indent=2))
        return test

    def ab(self):
        res = json.loads((REP / "ab_results.json").read_text(encoding="utf-8"))
        daily = pd.read_csv(REP / "ab_by_day.csv", parse_dates=["day"])
        fig, ax = plt.subplots(figsize=(10, 4))
        ax.plot(daily.day, daily.control * 100, color=NEUTRAL, lw=2, marker="o", ms=4,
                label=self.t["ab_ctrl"])
        ax.plot(daily.day, daily.treatment * 100, color=BLUE, lw=2, marker="o", ms=4,
                label=self.t["ab_trt"])
        ax.set_ylim(9, 15)
        ax.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%m-%d"))
        ax.legend(loc="upper left", ncols=2)
        ax.set_title(self.t["ab_day_title"])
        self.save(fig, "ab_by_day")

        z = res["ztest"]
        rows = [(self.t["ab_all"], z, True)] + [(c["country"], c, False) for c in res["by_country"]]
        fig, ax = plt.subplots(figsize=(10, 3.4))
        ax.grid(axis="x")
        ax.grid(axis="y", visible=False)
        for y, (name, r, main) in enumerate(rows):
            lo, hi = (v * 100 for v in r["ci95_abs"])
            d = r["diff_abs"] * 100
            col = BLUE if main else INK2
            ax.plot([lo, hi], [y, y], color=col, lw=3 if main else 2, solid_capstyle="round")
            ax.plot(d, y, "o", color=col, ms=9 if main else 7, mec="white", mew=2)
            ax.text(hi + 0.08, y, f"{d:+.2f} [{lo:+.2f}; {hi:+.2f}]", va="center",
                    fontsize=8.5, color=INK2)
        ax.axvline(0, color=INK, lw=1, ls=(0, (4, 3)))
        ax.set_yticks(range(len(rows)), [r[0] for r in rows])
        ax.set_xlim(-2.0, 1.6)
        ax.set_xlabel(self.t["ab_ci_x"])
        ax.set_title(self.t["ab_ci_title"])
        ax.invert_yaxis()
        self.save(fig, "ab_ci")
        return res


REPO = "https://github.com/daniilganiev/product-analytics"

I18N = {
    "ru": {
        "title": "Продуктовая аналитика e-commerce: Olist и A/B-тест",
        "desc": "Когортный retention, воронка, LTV и разбор A/B-теста на публичных данных. SQL, Python, статистика.",
        "brand": "Продуктовая аналитика e-commerce",
        "h1": "Маркетплейс растёт за счёт новых покупателей, а старые не возвращаются",
        "lead": "99 тысяч заказов маркетплейса Olist (Бразилия, 2017–2018) и A/B-тест посадочной страницы "
                "на 290 тысяч пользователей. SQL в DuckDB, статистика в Python.",
        "hero_cap": "покупателей возвращаются через месяц после первой покупки",
        "kpis": [["{orders}", "заказов, {buyers} покупателей"],
                 ["{rep}", "довольных клиентов покупают повторно"],
                 ["{late} / {ontime}", "плохих отзывов при опоздании и в срок"],
                 ["{lift}", "lift новой страницы, p = {p}: не выкатываем"]],
        "tabs": ["Обзор", "Удержание", "Гипотезы и A/B"],
        "rev_t": "Выручка растёт за счёт новых покупателей",
        "rev_s": "Выручка по месяцам, R$",
        "rev_n": "В каждом месяце <b>{new_share}</b> покупателей — новые. Рост держится на привлечении, "
                 "а не на возвратах.",
        "arpu_t": "ARPU и средний чек стоят на месте",
        "arpu_s": "Выручка на покупателя и на заказ по месяцам, R$",
        "arpu_n": "ARPU в среднем <b>{arpu}</b> и почти совпадает со средним чеком: покупатель делает один заказ в месяц и не возвращается.",
        "arpu": "ARPU", "aov": "Средний чек",
        "ret_t": "Когортный retention: почти никто не возвращается",
        "ret_s": "Доля покупателей когорты, сделавших заказ через N месяцев после первого, %",
        "ret_x": "Месяцев после первой покупки",
        "ret_n": "В среднем <b>{m1}</b> покупателей заказывают снова в первый месяц, дальше кривая лежит около нуля. "
                 "Главная точка роста — повторные покупки.",
        "hm_tip": "Когорта {c}, месяц {m}",
        "fun_t": "Воронка заказа",
        "fun_s": "Заказы на каждом шаге",
        "fun_n": "Операционка почти без потерь: доставлено <b>{deliv}</b> заказов. Провал в конце — повторно покупают "
                 "<b>{rep}</b> довольных клиентов.",
        "steps": ["Заказ оформлен", "Оплата подтверждена", "Передан в доставку", "Доставлен", "Отзыв 4–5★",
                  "Повторная покупка"],
        "ltv_t": "Накопительный LTV почти не растёт после первого заказа",
        "ltv_s": "Выручка на покупателя когорты, R$, по месяцам после первой покупки",
        "ltv_n": "За год LTV прибавляет 1–3% к первому чеку. Окупаемость привлечения считаем по первому заказу, "
                 "пока нет механик возврата.",
        "ltv_tip": "Месяц {m} после первой покупки",
        "del_t": "Опоздание доставки в разы повышает долю плохих отзывов",
        "del_s": "Доля отзывов 1–2★ по дате доставки относительно обещанной",
        "del_n": "<b>{late}</b> плохих отзывов при опоздании против <b>{ontime}</b> в срок (χ² = {chi2}, p &lt; 0,001). "
                 "Это корреляция: опаздывают чаще дальние регионы и крупные товары. Причинность проверять A/B-тестом "
                 "честной даты доставки.",
        "del_b": ["Раньше на 7+ дней", "В срок", "Опоздание 1–7 дней", "Опоздание 8+ дней"],
        "day_t": "Конверсия по дням: группы идут вровень",
        "day_s": "Доля пользователей, совершивших покупку",
        "day_n": "Линии переплетаются весь тест, эффекта новизны или привыкания не видно.",
        "ctrl": "Control, старая страница", "trt": "Treatment, новая страница",
        "ci_t": "Разница treatment − control с 95% ДИ",
        "ci_s": "Процентные пункты, по всем пользователям и по странам",
        "ci_n": "Все интервалы пересекают ноль, по странам эффекта нет и после поправки Холма.",
        "ab_all": "Все",
        "dec_t": "Решение по A/B-тесту",
        "dec_v": "Не выкатываем",
        "facts": [["Пользователей", "{n_ab} после очистки, SRM нет (p = {srm})"],
                  ["Конверсия", "{cr_c} → {cr_t}"],
                  ["Разница", "{diff} п.п., 95% ДИ [{lo}; {hi}]"],
                  ["Lift", "{lift}, бутстрэп-ДИ [{blo}; {bhi}]"],
                  ["z-тест", "p = {p}"],
                  ["MDE", "{mde} относительного прироста"],
                  ["P(новая лучше)", "{prob}"]],
        "memo": "Меморандум с обоснованием",
        "csv": "Данные графика (CSV)", "json": "Результаты теста (JSON)",
        "foot": "Публичные данные: Olist (CC BY-NC-SA 4.0), учебный A/B-датасет Udacity. Код и SQL:",
        "u_orders": "заказов", "u_new": "покупателей — новые", "u_of": "из", "u_from_start": "от начала",
        "u_from_prev": "от прошлого шага", "u_bad": "отзывов 1–2★", "u_score": "Средняя оценка",
        "u_diff": "Разница", "pp": "п.п.", "u_users": "пользователей",
    },
    "en": {
        "title": "Product analytics: Olist e-commerce and an A/B test",
        "desc": "Cohort retention, funnel, LTV and an end-to-end A/B test analysis on public data. SQL, Python, statistics.",
        "brand": "E-commerce product analytics",
        "h1": "The marketplace grows on new buyers, and almost nobody comes back",
        "lead": "99k orders from the Olist marketplace (Brazil, 2017–2018) and a landing-page A/B test on "
                "290k users. SQL in DuckDB, statistics in Python.",
        "hero_cap": "of buyers order again in the month after their first purchase",
        "kpis": [["{orders}", "orders from {buyers} buyers"],
                 ["{rep}", "of satisfied customers buy again"],
                 ["{late} / {ontime}", "bad reviews when late vs on time"],
                 ["{lift}", "new page lift, p = {p}: do not ship"]],
        "tabs": ["Overview", "Retention", "Hypotheses & A/B"],
        "rev_t": "Revenue grows with new buyers",
        "rev_s": "Monthly revenue, R$",
        "rev_n": "Every month <b>{new_share}</b> of buyers are new. Growth comes from acquisition, not from returning customers.",
        "arpu_t": "ARPU and average order value stay flat",
        "arpu_s": "Revenue per buyer and per order by month, R$",
        "arpu_n": "ARPU averages <b>{arpu}</b> and nearly equals AOV: a buyer places one order and does not come back.",
        "arpu": "ARPU", "aov": "Average order value",
        "ret_t": "Cohort retention: almost nobody comes back",
        "ret_s": "% of cohort buyers who ordered again N months after the first purchase",
        "ret_x": "Months since first purchase",
        "ret_n": "On average only <b>{m1}</b> of buyers order again in month one, and the curve stays near zero after that. "
                 "Repeat purchase is the main growth lever.",
        "hm_tip": "Cohort {c}, month {m}",
        "fun_t": "Order funnel",
        "fun_s": "Orders at each step",
        "fun_n": "Operations lose almost nothing: <b>{deliv}</b> of orders are delivered. The gap is at the end: only "
                 "<b>{rep}</b> of satisfied customers buy again.",
        "steps": ["Order placed", "Payment approved", "Shipped", "Delivered", "Review 4–5★", "Repeat purchase"],
        "ltv_t": "Cumulative LTV barely grows after the first order",
        "ltv_s": "Revenue per cohort buyer, R$, by months since first purchase",
        "ltv_n": "LTV adds only 1–3% to the first order over a year. Judge acquisition payback on the first order "
                 "until retention mechanics exist.",
        "ltv_tip": "Month {m} after first purchase",
        "del_t": "Late delivery multiplies bad reviews",
        "del_s": "Share of 1–2★ reviews by delivery vs promised date",
        "del_n": "<b>{late}</b> bad reviews when late vs <b>{ontime}</b> on time (χ² = {chi2}, p &lt; 0.001). "
                 "This is correlation: remote regions and bulky items are late more often. Causality needs an A/B "
                 "test of honest delivery dates.",
        "del_b": ["7+ days early", "On time", "1–7 days late", "8+ days late"],
        "day_t": "Daily conversion: groups move together",
        "day_s": "Share of users who purchased",
        "day_n": "The lines cross throughout the test, with no novelty or change-aversion effect.",
        "ctrl": "Control, old page", "trt": "Treatment, new page",
        "ci_t": "Treatment − control with 95% CI",
        "ci_s": "Percentage points, all users and by country",
        "ci_n": "Every interval crosses zero; no country shows an effect after Holm correction.",
        "ab_all": "All",
        "dec_t": "A/B test decision",
        "dec_v": "Do not ship",
        "facts": [["Users", "{n_ab} after cleaning, no SRM (p = {srm})"],
                  ["Conversion", "{cr_c} → {cr_t}"],
                  ["Difference", "{diff} pp, 95% CI [{lo}; {hi}]"],
                  ["Lift", "{lift}, bootstrap CI [{blo}; {bhi}]"],
                  ["z-test", "p = {p}"],
                  ["MDE", "{mde} relative"],
                  ["P(new is better)", "{prob}"]],
        "memo": "Decision memo",
        "csv": "Chart data (CSV)", "json": "Test results (JSON)",
        "foot": "Public data: Olist (CC BY-NC-SA 4.0), Udacity A/B test dataset. Code and SQL:",
        "u_orders": "orders", "u_new": "of buyers are new", "u_of": "of", "u_from_start": "of all orders",
        "u_from_prev": "of previous step", "u_bad": "1–2★ reviews", "u_score": "Average score",
        "u_diff": "Difference", "pp": "pp", "u_users": "users",
    },
}


def dashboard_data(lang: str, dt: dict, ab: dict) -> dict:
    ru = lang == "ru"
    sp = lambda n: f"{n:,}".replace(",", " " if ru else ",")
    dec = (lambda s: s.replace(".", ",").replace("-", "−")) if ru else (lambda s: s.replace("-", "−"))
    pc = lambda x, d=1: dec(f"{x * 100:.{d}f}%")

    kpi = pd.read_csv(REP / "04_monthly_kpi.csv")
    ret = pd.read_csv(REP / "01_cohort_retention.csv")
    fun = pd.read_csv(REP / "02_order_funnel.csv")
    ltv = pd.read_csv(REP / "03_ltv_arpu.csv")
    dlv = pd.read_csv(REP / "05_delivery_vs_review.csv")
    day = pd.read_csv(REP / "ab_by_day.csv")

    m1 = ret[ret.month_n == 1]
    m1_avg = m1.active_users.sum() / m1.cohort_users.sum()
    cohorts = []
    for c, g in ret[(ret.month_n >= 1) & (ret.month_n <= 12)].groupby("cohort_month"):
        v = dict(zip(g.month_n, g.retention))
        cohorts.append({"c": c[:7], "n": int(g.cohort_users.iloc[0]), "v": [v.get(m) for m in range(1, 13)]})
    picks = ["2017-01-01", "2017-04-01", "2017-07-01", "2017-10-01", "2018-01-01"]
    ltv_rows = [{"c": c[:7], "v": ltv[ltv.cohort_month == c].sort_values("month_n").cum_ltv.round(2).tolist()}
                for c in picks]
    z = ab["ztest"]
    ci = [{"name": None, "d": z["diff_abs"] * 100, "lo": z["ci95_abs"][0] * 100, "hi": z["ci95_abs"][1] * 100,
           "p": z["p_value"]}]
    ci += [{"name": r["country"], "users": r["users"], "d": r["diff_abs"] * 100, "lo": r["ci95_abs"][0] * 100,
            "hi": r["ci95_abs"][1] * 100, "p": r["p_value"], "p_holm": r["p_holm"]} for r in ab["by_country"]]
    buyers = pd.read_csv(ROOT / "datalens" / "orders.csv", usecols=["user_id"]).user_id.nunique()
    new_min = kpi.new_share[kpi.month >= "2017-02-01"].min()  # January 2017 is the first month, all buyers new
    boot = ab["bootstrap"]["lift_ci95"]
    fmt = {
        "orders": sp(int(fun.loc[0, "orders"])), "buyers": sp(int(buyers)),
        "rep": pc(fun.loc[5, "orders"] / fun.loc[4, "orders"]),
        "late": pc(dt["bad_share_late"], 0), "ontime": pc(dt["bad_share_on_time"], 0), "chi2": sp(int(dt["chi2"])),
        "lift": dec(f"{z['lift_rel'] * 100:+.1f}%"), "p": dec(f"{z['p_value']:.2f}"),
        "n_ab": sp(ab["cleaning"]["clean_rows"]), "srm": dec(f"{ab['srm']['p_value']:.2f}"),
        "cr_c": pc(z["cr_control"], 2), "cr_t": pc(z["cr_treatment"], 2),
        "diff": dec(f"{z['diff_abs'] * 100:+.2f}"), "lo": dec(f"{z['ci95_abs'][0] * 100:+.2f}"),
        "hi": dec(f"{z['ci95_abs'][1] * 100:+.2f}"), "blo": dec(f"{boot[0] * 100:+.1f}%"),
        "bhi": dec(f"{boot[1] * 100:+.1f}%"), "mde": pc(ab["mde"]["mde_rel"]),
        "prob": pc(ab["bootstrap"]["prob_treatment_better"], 0), "m1": pc(m1_avg, 2),
        "deliv": pc(fun.loc[3, "conv_from_start"]), "arpu": f"R$ {kpi.arpu.mean():.0f}",
        "new_share": ("не менее " if ru else "at least ") + pc(new_min, 0),
    }
    return {
        "m1": m1_avg, "fmt": fmt,
        "monthly": [{"month": r.month[:7], "revenue": r.revenue, "orders": int(r.orders), "new_share": r.new_share,
                     "arpu": r.arpu, "aov": r.aov} for r in kpi.itertuples()],
        "cohorts": cohorts,
        "funnel": [{"n": int(r.orders), "p": float(r.conv_from_prev) if r.conv_from_prev == r.conv_from_prev else 1.0}
                   for r in fun.itertuples()],
        "ltv": ltv_rows,
        "delivery": [{"bad": r.share_bad_reviews, "orders": int(r.orders), "score": r.avg_score} for r in dlv.itertuples()],
        "ab_daily": [{"day": r.day, "c": r.control, "t": r.treatment} for r in day.itertuples()],
        "ab_ci": ci,
    }


def build_html(lang: str, dt: dict, ab: dict) -> None:
    t = I18N[lang]
    data = dashboard_data(lang, dt, ab)
    other = "dashboard.html" if lang == "ru" else "dashboard.ru.html"
    switch = ('<span aria-current="true">RU</span><a href="{o}" hreflang="en">EN</a>' if lang == "ru"
              else '<a href="{o}" hreflang="ru">RU</a><span aria-current="true">EN</span>').format(o=other)
    tpl = (ROOT / "scripts" / "dashboard_template.html").read_text(encoding="utf-8")
    html = (tpl.replace("__LANG__", lang).replace("__TITLE__", t["title"]).replace("__DESC__", t["desc"])
            .replace("__BRAND__", t["brand"]).replace("__LANGSWITCH__", switch).replace("__REPO__", REPO)
            .replace("__I18N__", json.dumps(t, ensure_ascii=False))
            .replace("__DATA__", json.dumps(data, ensure_ascii=False)))
    name = "dashboard.html" if lang == "en" else "dashboard.ru.html"
    (REP / name).write_text(html, encoding="utf-8")
    print(f"{name} built")


def build(lang: str) -> None:
    b = Builder(lang)
    b.retention()
    b.funnel()
    b.ltv()
    b.kpi()
    dt = b.delivery()
    ab = b.ab()
    build_html(lang, dt, ab)


if __name__ == "__main__":
    for lang in (sys.argv[1:] or ["en", "ru"]):
        build(lang)

"""Строит графики из reports/*.csv и собирает статичный дашборд reports/dashboard.html."""
from pathlib import Path
import base64
import io
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
REP = ROOT / "reports"
CH = REP / "charts"
CH.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "font.size": 10})
BLUE, GREY, RED = "#2a6fdb", "#9aa4b2", "#d9534f"


def save(fig, name: str) -> str:
    fig.tight_layout()
    fig.savefig(CH / f"{name}.png")
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def cohort_heatmap() -> str:
    df = pd.read_csv(REP / "01_cohort_retention.csv", parse_dates=["cohort_month"])
    df = df[(df.month_n >= 1) & (df.month_n <= 12)]
    pv = df.pivot(index="cohort_month", columns="month_n", values="retention").fillna(0) * 100
    fig, ax = plt.subplots(figsize=(9, 5.5))
    im = ax.imshow(pv.values, cmap="Blues", aspect="auto")
    ax.set_xticks(range(len(pv.columns)), pv.columns)
    ax.set_yticks(range(len(pv.index)), [d.strftime("%Y-%m") for d in pv.index])
    for i in range(pv.shape[0]):
        for j in range(pv.shape[1]):
            v = pv.values[i, j]
            if v > 0:
                ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=7)
    ax.set_xlabel("Месяц после первой покупки")
    ax.set_title("Когортный retention, % покупателей когорты")
    fig.colorbar(im, ax=ax, shrink=0.8)
    return save(fig, "cohort_retention")


def funnel() -> str:
    df = pd.read_csv(REP / "02_order_funnel.csv")
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.barh(df.step[::-1], df.orders[::-1], color=BLUE)
    for y, (o, c) in enumerate(zip(df.orders[::-1], df.conv_from_start[::-1])):
        ax.text(o, y, f"  {o:,} ({c:.1%})".replace(",", " "), va="center")
    ax.set_xlim(0, df.orders.max() * 1.3)
    ax.set_title("Воронка заказа: от оформления до повторной покупки")
    return save(fig, "order_funnel")


def ltv() -> str:
    df = pd.read_csv(REP / "03_ltv_arpu.csv", parse_dates=["cohort_month"])
    fig, ax = plt.subplots(figsize=(9, 4))
    for cm, g in df.groupby("cohort_month"):
        if cm.month in (1, 4, 7, 10) or cm == df.cohort_month.min():
            ax.plot(g.month_n, g.cum_ltv, marker="o", ms=3, label=cm.strftime("%Y-%m"))
    ax.set_xlabel("Месяц жизни когорты")
    ax.set_ylabel("Накопленный LTV, R$")
    ax.set_title("LTV по когортам почти не растёт после первой покупки")
    ax.legend(title="Когорта", fontsize=8)
    return save(fig, "ltv_curves")


def kpi() -> tuple[str, pd.DataFrame]:
    df = pd.read_csv(REP / "04_monthly_kpi.csv", parse_dates=["month"])
    fig, ax1 = plt.subplots(figsize=(9, 4))
    ax1.bar(df.month, df.revenue / 1e6, width=20, color=BLUE, label="Выручка, млн R$")
    ax2 = ax1.twinx()
    ax2.plot(df.month, df.arpu, color=RED, marker="o", ms=3, label="ARPU, R$")
    ax1.set_ylabel("Выручка, млн R$")
    ax2.set_ylabel("ARPU, R$")
    ax1.set_title("Выручка растёт за счёт новых покупателей, ARPU стоит на месте")
    fig.legend(loc="upper left", bbox_to_anchor=(0.08, 0.9))
    return save(fig, "monthly_kpi"), df


def delivery() -> tuple[str, dict]:
    df = pd.read_csv(REP / "05_delivery_vs_review.csv")
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(df.delivery_bucket, df.share_bad_reviews * 100, color=[GREY, GREY, RED, RED])
    for x, v in enumerate(df.share_bad_reviews * 100):
        ax.text(x, v + 1, f"{v:.0f}%", ha="center")
    ax.set_ylabel("Доля отзывов 1–2 звезды, %")
    ax.set_title("Опоздание доставки в разы повышает долю плохих отзывов")
    plt.setp(ax.get_xticklabels(), fontsize=8)
    # хи-квадрат: «в срок или раньше» против «опоздал»
    on = df.iloc[:2]
    late = df.iloc[2:]
    bad_on = (on.orders * on.share_bad_reviews).sum()
    bad_late = (late.orders * late.share_bad_reviews).sum()
    table = [[bad_on, on.orders.sum() - bad_on], [bad_late, late.orders.sum() - bad_late]]
    chi2, p, _, _ = stats.chi2_contingency(table)
    test = {"bad_share_on_time": round(bad_on / on.orders.sum(), 4),
            "bad_share_late": round(bad_late / late.orders.sum(), 4),
            "chi2": round(float(chi2), 1), "p_value": float(p)}
    (REP / "delivery_test.json").write_text(json.dumps(test, indent=2))
    return save(fig, "delivery_vs_review"), test


def ab_charts() -> tuple[str, str, dict]:
    res = json.loads((REP / "ab_results.json").read_text())
    daily = pd.read_csv(REP / "ab_by_day.csv", parse_dates=["day"])
    fig, ax = plt.subplots(figsize=(9, 3.5))
    ax.plot(daily.day, daily.control * 100, marker="o", ms=3, color=GREY, label="control (старая)")
    ax.plot(daily.day, daily.treatment * 100, marker="o", ms=3, color=BLUE, label="treatment (новая)")
    ax.set_ylabel("Конверсия, %")
    ax.set_title("Конверсия по дням: группы идут вровень, эффекта новизны нет")
    ax.legend()
    day_png = save(fig, "ab_by_day")

    z = res["ztest"]
    rows = [("Все", z)] + [(c["country"], c) for c in res["by_country"]]
    fig, ax = plt.subplots(figsize=(9, 3))
    for y, (name, r) in enumerate(rows):
        lo, hi = (v * 100 for v in r["ci95_abs"])
        d = r["diff_abs"] * 100
        ax.plot([lo, hi], [y, y], color=BLUE, lw=2)
        ax.plot(d, y, "o", color=BLUE)
    ax.axvline(0, color=RED, ls="--", lw=1)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.set_xlabel("Разница конверсий treatment − control, п.п. (95% ДИ)")
    ax.set_title("Все интервалы пересекают ноль")
    ax.invert_yaxis()
    ci_png = save(fig, "ab_ci")
    return day_png, ci_png, res


def main() -> None:
    h = cohort_heatmap()
    f = funnel()
    l = ltv()
    k, kdf = kpi()
    d, dtest = delivery()
    abd, abc, ab = ab_charts()
    fun = pd.read_csv(REP / "02_order_funnel.csv")
    ret = pd.read_csv(REP / "01_cohort_retention.csv")
    m1 = ret[ret.month_n == 1]
    m1_avg = (m1.active_users.sum() / m1.cohort_users.sum())
    full = kdf[(kdf.month >= "2017-01-01") & (kdf.month <= "2018-08-01")]
    repeat_share = fun.loc[5, "orders"] / fun.loc[4, "orders"]
    z = ab["ztest"]

    tiles = [
        ("Заказов в анализе", f"{fun.loc[0, 'orders']:,}".replace(",", " ")),
        ("Retention 1-го месяца", f"{m1_avg:.2%}"),
        ("Доля плохих отзывов при опоздании", f"{dtest['bad_share_late']:.0%} против {dtest['bad_share_on_time']:.0%}"),
        ("Средний ARPU в месяц", f"R$ {full.arpu.mean():.0f}"),
        ("A/B: lift новой страницы", f"{z['lift_rel']:+.1%}, p = {z['p_value']:.2f}"),
    ]
    tile_html = "".join(f'<div class="tile"><div class="v">{v}</div><div class="k">{k_}</div></div>'
                        for k_, v in tiles)

    def img(b64, alt):
        return f'<img alt="{alt}" src="data:image/png;base64,{b64}">'

    html = f"""<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<title>Продуктовая аналитика e-commerce: Olist</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
body{{font-family:-apple-system,Segoe UI,Roboto,sans-serif;max-width:980px;margin:32px auto;padding:0 16px;color:#1d2430}}
h1{{font-size:26px;margin-bottom:4px}} h2{{margin-top:40px;font-size:19px}}
.sub{{color:#5b6573}} .tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:24px 0}}
.tile{{border:1px solid #e3e7ee;border-radius:10px;padding:14px}} .v{{font-size:20px;font-weight:600}} .k{{color:#5b6573;font-size:13px;margin-top:4px}}
img{{width:100%;border:1px solid #eef1f5;border-radius:8px}} p{{line-height:1.55}}
</style></head><body>
<h1>Продуктовая аналитика e-commerce</h1>
<div class="sub">Публичный датасет Olist (бразильский маркетплейс, 2017–2018) и публичный A/B-тест посадочной страницы. SQL в DuckDB, расчёты в Python.</div>
<div class="tiles">{tile_html}</div>

<h2>1. Retention: почти все покупатели приходят один раз</h2>
{img(h, "Когортный retention")}
<p>В среднем только {m1_avg:.2%} покупателей возвращаются в первый месяц после покупки, дальше кривая лежит около нуля.
Рост маркетплейса держится на привлечении новых покупателей. Главная точка роста: повторные покупки.</p>

<h2>2. Воронка заказа</h2>
{img(f, "Воронка")}
<p>Операционные шаги проходят почти без потерь (до доставки доходит {fun.loc[3, 'conv_from_start']:.1%} заказов).
Узкое место в конце: довольных клиентов много, но к повторной покупке приходит лишь {repeat_share:.1%} из них.</p>

<h2>3. LTV по когортам</h2>
{img(l, "LTV")}
<p>LTV почти равен первому чеку и за год прибавляет единицы процентов. Окупаемость привлечения
нужно считать по первому заказу, пока не запущены механики возврата.</p>

<h2>4. Выручка и ARPU по месяцам</h2>
{img(k, "KPI")}

<h2>5. Гипотеза: опоздание доставки убивает оценку</h2>
{img(d, "Доставка и отзывы")}
<p>При опоздании доля отзывов 1–2 звезды {dtest['bad_share_late']:.0%} против {dtest['bad_share_on_time']:.0%}
у заказов, доставленных в срок (χ² = {dtest['chi2']:.0f}, p &lt; 0,001). Это корреляция, а не доказанная причина:
опаздывают чаще дальние регионы и крупные товары. Следующий шаг — A/B-тест честной даты доставки или
проактивного уведомления об опоздании.</p>

<h2>6. A/B-тест новой посадочной страницы</h2>
{img(abd, "A/B по дням")}
{img(abc, "Доверительные интервалы")}
<p>Выборка {ab['cleaning']['clean_rows']:,} пользователей после очистки, SRM нет (p = {ab['srm']['p_value']}).
Конверсия: control {z['cr_control']:.2%}, treatment {z['cr_treatment']:.2%}, разница {z['diff_abs']*100:+.2f} п.п.
(95% ДИ от {z['ci95_abs'][0]*100:.2f} до {z['ci95_abs'][1]*100:+.2f}), p = {z['p_value']:.2f}.
MDE при таком объёме ≈ {ab['mde']['mde_rel']:.1%} относительного прироста. Решение: новую страницу не выкатывать.
Подробности в <code>ab/memo.md</code>.</p>
</body></html>""".replace(f"{ab['cleaning']['clean_rows']:,}", f"{ab['cleaning']['clean_rows']:,}".replace(",", " "))
    (REP / "dashboard.html").write_text(html, encoding="utf-8")
    print("dashboard.html готов;", json.dumps(dtest), f"m1={m1_avg:.4f}", f"arpu={full.arpu.mean():.1f}",
          f"repeat={repeat_share:.4f}")


if __name__ == "__main__":
    main()

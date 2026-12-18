"""Разбор A/B-теста новой посадочной страницы (публичный датасет ab_data.csv).

Шаги: очистка → SRM → MDE и мощность → z-тест долей → ДИ и lift →
бутстрэп → устойчивость по дням и странам → вывод в reports/ab_results.json.
"""
from pathlib import Path
import json

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import proportion_effectsize, proportions_ztest
from statsmodels.stats.multitest import multipletests

ROOT = Path(__file__).resolve().parent.parent
ALPHA, POWER = 0.05, 0.80
rng = np.random.default_rng(42)


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    log = {"raw_rows": len(df)}
    # control должен видеть old_page, treatment — new_page; остальное — ошибка сплита
    ok = ((df.group == "control") & (df.landing_page == "old_page")) | \
         ((df.group == "treatment") & (df.landing_page == "new_page"))
    log["mismatched_rows"] = int((~ok).sum())
    df = df[ok]
    log["duplicate_users"] = int(df.user_id.duplicated().sum())
    df = df.drop_duplicates("user_id", keep="first")
    log["clean_rows"] = len(df)
    return df, log


def srm(df: pd.DataFrame) -> dict:
    counts = df.group.value_counts()
    exp = [len(df) / 2] * 2
    chi2, p = stats.chisquare([counts["control"], counts["treatment"]], exp)
    return {"control": int(counts["control"]), "treatment": int(counts["treatment"]),
            "chi2": round(float(chi2), 3), "p_value": round(float(p), 4),
            "srm_detected": bool(p < 0.001)}


def mde(baseline: float, n_per_group: int) -> dict:
    """MDE при фактическом размере групп и размер выборки под разные lift."""
    power = NormalIndPower()
    es = power.solve_power(nobs1=n_per_group, alpha=ALPHA, power=POWER, ratio=1)
    # обратный переход от Cohen's h к абсолютной разнице долей
    p2 = np.sin(np.arcsin(np.sqrt(baseline)) + es / 2) ** 2
    target = {}
    for rel in (0.01, 0.02, 0.05):
        h = proportion_effectsize(baseline * (1 + rel), baseline)
        target[f"n_per_group_for_{int(rel*100)}pct_lift"] = int(np.ceil(
            power.solve_power(effect_size=h, alpha=ALPHA, power=POWER, ratio=1)))
    return {"baseline": round(baseline, 4),
            "mde_abs": round(float(p2 - baseline), 4),
            "mde_rel": round(float(p2 / baseline - 1), 4), **target}


def ztest(df: pd.DataFrame) -> dict:
    g = df.groupby("group").converted.agg(["sum", "count"])
    x = [g.loc["treatment", "sum"], g.loc["control", "sum"]]
    n = [g.loc["treatment", "count"], g.loc["control", "count"]]
    z, p = proportions_ztest(x, n, alternative="two-sided")
    pt, pc = x[0] / n[0], x[1] / n[1]
    se = np.sqrt(pt * (1 - pt) / n[0] + pc * (1 - pc) / n[1])
    zc = stats.norm.ppf(1 - ALPHA / 2)
    return {"cr_control": round(pc, 5), "cr_treatment": round(pt, 5),
            "diff_abs": round(pt - pc, 5),
            "ci95_abs": [round(pt - pc - zc * se, 5), round(pt - pc + zc * se, 5)],
            "lift_rel": round(pt / pc - 1, 4),
            "z": round(float(z), 3), "p_value": round(float(p), 4)}


def bootstrap_lift(df: pd.DataFrame, b: int = 5000) -> dict:
    c = df.loc[df.group == "control", "converted"].to_numpy()
    t = df.loc[df.group == "treatment", "converted"].to_numpy()
    # бутстрэп по суммам: биномиальная выборка эквивалентна ресемплу бинарного вектора
    cs = rng.binomial(len(c), c.mean(), b) / len(c)
    ts = rng.binomial(len(t), t.mean(), b) / len(t)
    lift = ts / cs - 1
    return {"lift_ci95": [round(float(np.percentile(lift, 2.5)), 4),
                          round(float(np.percentile(lift, 97.5)), 4)],
            "prob_treatment_better": round(float((lift > 0).mean()), 3)}


def by_segment(df: pd.DataFrame, countries: pd.DataFrame) -> list[dict]:
    m = df.merge(countries, on="user_id", how="left")
    rows = []
    for country, g in m.groupby("country"):
        r = ztest(g)
        rows.append({"country": country, "users": len(g), **r})
    # поправка на множественные сравнения
    p_adj = multipletests([r["p_value"] for r in rows], method="holm")[1]
    for r, pa in zip(rows, p_adj):
        r["p_holm"] = round(float(pa), 4)
    return rows


def by_day(df: pd.DataFrame) -> pd.DataFrame:
    d = df.assign(day=pd.to_datetime(df.timestamp).dt.date)
    return (d.pivot_table(index="day", columns="group", values="converted", aggfunc="mean")
             .reset_index())


def main() -> None:
    raw = pd.read_csv(ROOT / "data" / "ab" / "ab_data.csv")
    countries = pd.read_csv(ROOT / "data" / "ab" / "countries.csv")
    df, log = clean(raw)
    baseline = df.loc[df.group == "control", "converted"].mean()
    n = int(df.group.value_counts().min())
    res = {"cleaning": log, "srm": srm(df), "mde": mde(baseline, n),
           "ztest": ztest(df), "bootstrap": bootstrap_lift(df),
           "by_country": by_segment(df, countries),
           "period": [str(pd.to_datetime(df.timestamp).min().date()),
                      str(pd.to_datetime(df.timestamp).max().date())]}
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    (out / "ab_results.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, default=int))
    by_day(df).to_csv(out / "ab_by_day.csv", index=False)
    print(json.dumps(res, ensure_ascii=False, indent=2, default=int))


if __name__ == "__main__":
    main()

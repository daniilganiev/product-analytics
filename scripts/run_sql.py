"""Runs the SQL in sql/ on DuckDB and saves results to reports/*.csv."""
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
QUERIES = ["01_cohort_retention", "02_order_funnel", "03_ltv_arpu",
           "04_monthly_kpi", "05_delivery_vs_review"]


def main() -> None:
    con = duckdb.connect(str(ROOT / "data" / "olist.duckdb"))
    con.execute(f"SET file_search_path='{ROOT}'")
    con.execute((ROOT / "sql" / "00_load.sql").read_text(encoding="utf-8"))
    out = ROOT / "reports"
    out.mkdir(exist_ok=True)
    for name in QUERIES:
        df = con.execute((ROOT / "sql" / f"{name}.sql").read_text(encoding="utf-8")).df()
        df.to_csv(out / f"{name}.csv", index=False)
        print(f"{name}: {len(df)} строк")
    rows = con.execute("SELECT COUNT(*), COUNT(DISTINCT user_id) FROM fct_orders").fetchone()
    print(f"fct_orders: {rows[0]} заказов, {rows[1]} покупателей")


if __name__ == "__main__":
    main()

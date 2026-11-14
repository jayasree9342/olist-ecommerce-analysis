"""
Step 3 - Deeper analysis in Python (pandas) + static charts.

  A. How much of the "bad review" problem is caused by late delivery?
  B. What-if: average rating if late orders were delivered on time
  C. Seller concentration (Pareto / 80-20)
  D. Monthly cohort retention of customers

Outputs: outputs/charts/*.png, outputs/insights.json, outputs/cohort_retention.csv
Run from the project root:  python src/03_analysis.py
"""
import json
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
CH = OUT / "charts"
CH.mkdir(parents=True, exist_ok=True)
con = sqlite3.connect(ROOT / "data" / "olist.db")

plt.rcParams.update({"figure.dpi": 120, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 11})
BLUE, RED, GREY = "#2a78d6", "#d03b3b", "#9ca3af"
insights = {}

# ------------------------------------------------------------------ A + B
df = pd.read_sql("""
    SELECT o.order_id, o.is_late, o.delay_days, r.review_score
    FROM orders o JOIN reviews r ON r.order_id = o.order_id
    WHERE o.is_delivered = 1
""", con)
bad = df.review_score <= 2
late_share_orders = df.is_late.mean()
late_share_bad = df.loc[bad, "is_late"].mean()
avg_now = df.review_score.mean()
on_time_avg = df.loc[df.is_late == 0, "review_score"].mean()
late_avg = df.loc[df.is_late == 1, "review_score"].mean()
avg_if_on_time = df.review_score.where(df.is_late == 0, on_time_avg).mean()
bad_rate_on_time = (df.loc[df.is_late == 0, "review_score"] <= 2).mean()
bad_rate_late = (df.loc[df.is_late == 1, "review_score"] <= 2).mean()

insights["late_delivery"] = dict(
    late_pct_of_orders=round(100 * late_share_orders, 1),
    late_pct_of_1_2_star_reviews=round(100 * late_share_bad, 1),
    avg_review_on_time=round(on_time_avg, 2),
    avg_review_late=round(late_avg, 2),
    bad_review_rate_on_time_pct=round(100 * bad_rate_on_time, 1),
    bad_review_rate_late_pct=round(100 * bad_rate_late, 1),
    avg_review_now=round(avg_now, 2),
    avg_review_if_all_on_time=round(avg_if_on_time, 2),
)

# chart: review distribution on-time vs late
dist = (df.assign(group=df.is_late.map({0: "On time", 1: "Late"}))
          .groupby("group").review_score.value_counts(normalize=True).unstack(0) * 100)
ax = dist[["On time", "Late"]].plot.bar(color=[BLUE, RED], figsize=(6, 3.6), rot=0, width=0.75)
ax.set(title="Review score: on-time vs late orders", xlabel="Stars", ylabel="% of orders")
ax.legend(frameon=False)
plt.tight_layout(); plt.savefig(CH / "review_on_time_vs_late.png"); plt.close()

# ------------------------------------------------------------------ C. seller Pareto
sellers = pd.read_sql("""
    SELECT oi.seller_id, SUM(oi.price) AS revenue
    FROM order_items oi JOIN orders o ON o.order_id = oi.order_id AND o.is_delivered = 1
    GROUP BY oi.seller_id ORDER BY revenue DESC
""", con)
sellers["cum_share"] = sellers.revenue.cumsum() / sellers.revenue.sum()
n80 = int((sellers.cum_share < 0.8).sum()) + 1
insights["seller_concentration"] = dict(
    active_sellers=len(sellers),
    sellers_for_80pct_revenue=n80,
    pct_of_sellers_for_80pct_revenue=round(100 * n80 / len(sellers), 1),
)
fig, ax = plt.subplots(figsize=(6, 3.6))
x = (pd.RangeIndex(1, len(sellers) + 1) / len(sellers)) * 100
ax.plot(x, sellers.cum_share * 100, color=BLUE, lw=2)
ax.axhline(80, color=GREY, ls="--", lw=1)
ax.axvline(100 * n80 / len(sellers), color=GREY, ls="--", lw=1)
ax.set(title=f"{100*n80/len(sellers):.0f}% of sellers generate 80% of revenue",
       xlabel="% of sellers (ranked by revenue)", ylabel="cumulative % of revenue")
plt.tight_layout(); plt.savefig(CH / "seller_pareto.png"); plt.close()

# ------------------------------------------------------------------ D. cohort retention
od = pd.read_sql("""
    SELECT c.customer_unique_id AS cust, o.order_purchase_timestamp AS ts
    FROM orders o JOIN customers c ON c.customer_id = o.customer_id
    WHERE o.order_status NOT IN ('canceled','unavailable')
""", con, parse_dates=["ts"])
od["month"] = od.ts.dt.to_period("M")
od["cohort"] = od.groupby("cust").month.transform("min")
od["age"] = (od.month - od.cohort).apply(lambda p: p.n)
od = od[(od.cohort >= "2017-01") & (od.cohort <= "2018-02")]          # cohorts with 6+ months of follow-up
sizes = od.groupby("cohort").cust.nunique()
active = od[od.age.between(1, 6)].groupby(["cohort", "age"]).cust.nunique().unstack(fill_value=0)
retention = (active.div(sizes, axis=0) * 100).round(2)
retention.columns = [f"month_{c}" for c in retention.columns]
retention.insert(0, "cohort_size", sizes)
retention.to_csv(OUT / "cohort_retention.csv")
# any repeat within 6 months
rep6 = od[od.age.between(1, 6)].cust.nunique() / od.cust.nunique()
insights["retention"] = dict(
    avg_month_1_retention_pct=round(retention["month_1"].mean(), 2),
    repeat_within_6_months_pct=round(100 * rep6, 2),
)

# ------------------------------------------------------------------ monthly trend chart
m = pd.read_csv(OUT / "sql" / "q02_monthly_trend.csv")
fig, ax = plt.subplots(figsize=(7, 3.6))
ax.bar(m.month, m.revenue / 1e3, color=[RED if mm == "2017-11" else BLUE for mm in m.month])
ax.set(title="Monthly revenue (BRL thousands) - Nov 2017 = Black Friday spike", ylabel="BRL k")
ax.tick_params(axis="x", rotation=60, labelsize=8)
plt.tight_layout(); plt.savefig(CH / "monthly_revenue.png"); plt.close()

# delay bucket chart
b = pd.read_csv(OUT / "sql" / "q05_delay_vs_review.csv")
fig, ax = plt.subplots(figsize=(6.5, 3.6))
labels = b.delivery_bucket.str[3:]
ax.bar(labels, b.avg_review, color=[BLUE, BLUE, RED, RED, RED])
for i, v in enumerate(b.avg_review):
    ax.text(i, v + 0.05, f"{v:.2f}", ha="center", fontsize=9)
ax.set(title="Average review score by delivery timing", ylabel="avg stars", ylim=(0, 5))
ax.tick_params(axis="x", labelsize=8)
plt.tight_layout(); plt.savefig(CH / "delay_vs_review.png"); plt.close()

(OUT / "insights.json").write_text(json.dumps(insights, indent=2))
print(json.dumps(insights, indent=2))
print("\nCohort retention (% of cohort buying again in month N):")
print(retention.to_string())

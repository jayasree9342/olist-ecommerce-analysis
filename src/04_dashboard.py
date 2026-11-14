"""
Step 4 - Build a one-page interactive dashboard (single HTML file, opens offline).

Reads the CSVs produced by steps 2 and 3, writes outputs/dashboard.html
Run from the project root:  python src/04_dashboard.py
"""
import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
SQL = OUT / "sql"
BLUE, RED, INK, MUTED, SURFACE = "#2a78d6", "#d03b3b", "#0b0b0b", "#52514e", "#fcfcfb"

kpi = pd.read_csv(SQL / "q01_kpi_overview.csv").iloc[0]
ins = json.loads((OUT / "insights.json").read_text())


def style(fig, title, height=340):
    fig.update_layout(
        title=dict(text=title, x=0, font=dict(size=15, color=INK)),
        height=height, margin=dict(l=10, r=10, t=50, b=10),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font=dict(family="Inter, Segoe UI, Arial, sans-serif", size=12, color=MUTED),
        showlegend=False, bargap=0.25,
        hoverlabel=dict(bgcolor="white", font_color=INK),
    )
    fig.update_xaxes(showgrid=False, linecolor="#d4d4d0")
    fig.update_yaxes(gridcolor="#ececea", zeroline=False)
    return fig


figs = []

# 1. monthly revenue
m = pd.read_csv(SQL / "q02_monthly_trend.csv")
f = go.Figure(go.Bar(x=m.month, y=m.revenue, marker_color=[RED if x == "2017-11" else BLUE for x in m.month],
                     customdata=m[["orders", "revenue_mom_pct"]],
                     hovertemplate="%{x}<br>Revenue: R$ %{y:,.0f}<br>Orders: %{customdata[0]:,}"
                                   "<br>MoM: %{customdata[1]}%<extra></extra>"))
f.add_annotation(x="2017-11", y=m.loc[m.month == "2017-11", "revenue"].iloc[0], text="Black Friday",
                 showarrow=False, yshift=12, font=dict(color=INK, size=11))
f.update_xaxes(type="category", tickangle=-45)
figs.append(style(f, "Monthly revenue (R$), Jan 2017 – Aug 2018"))

# 2. delay vs review
b = pd.read_csv(SQL / "q05_delay_vs_review.csv")
b["label"] = b.delivery_bucket.str[3:]
f = go.Figure(go.Bar(x=b.label, y=b.avg_review, marker_color=[BLUE, BLUE, RED, RED, RED],
                     text=b.avg_review.map("{:.2f}".format), textposition="outside",
                     textfont=dict(color=INK), customdata=b[["orders", "pct_1_or_2_star"]],
                     hovertemplate="%{x}<br>Avg review: %{y:.2f}<br>Orders: %{customdata[0]:,}"
                                   "<br>1–2 star: %{customdata[1]}%<extra></extra>"))
f.update_yaxes(range=[0, 5.3], title="avg stars")
figs.append(style(f, "Late orders get much worse reviews"))

# 3. late % by state
s = pd.read_csv(SQL / "q06_state_logistics.csv").sort_values("late_pct")
f = go.Figure(go.Bar(y=s.state, x=s.late_pct, orientation="h",
                     marker_color=[RED if v >= 12 else BLUE for v in s.late_pct],
                     customdata=s[["orders", "avg_delivery_days", "avg_review"]],
                     hovertemplate="%{y}<br>Late: %{x}%<br>Orders: %{customdata[0]:,}"
                                   "<br>Avg delivery: %{customdata[1]} days<br>Avg review: %{customdata[2]}<extra></extra>"))
f.update_xaxes(title="% of orders delivered late", ticksuffix="%")
figs.append(style(f, "Late-delivery rate by customer state (red = 12%+)", height=460))

# 4. top categories
c = pd.read_csv(SQL / "q03_top_categories.csv").sort_values("revenue")
f = go.Figure(go.Bar(y=c.category, x=c.revenue, orientation="h", marker_color=BLUE,
                     customdata=c[["orders", "revenue_share_pct"]],
                     hovertemplate="%{y}<br>Revenue: R$ %{x:,.0f}<br>Orders: %{customdata[0]:,}"
                                   "<br>Share: %{customdata[1]}%<extra></extra>"))
f.update_xaxes(title="revenue (R$)")
figs.append(style(f, "Top 10 categories by revenue", height=460))

# 5. category health
h = pd.read_csv(SQL / "q04_category_health.csv").head(8).iloc[::-1]
f = go.Figure(go.Bar(y=h.category, x=h.avg_review, orientation="h",
                     marker_color=[RED if v < 4.05 else BLUE for v in h.avg_review],
                     text=h.avg_review.map("{:.2f}".format), textposition="outside", textfont=dict(color=INK),
                     customdata=h[["orders", "late_pct", "avg_freight"]],
                     hovertemplate="%{y}<br>Avg review: %{x:.2f}<br>Orders: %{customdata[0]:,}"
                                   "<br>Late: %{customdata[1]}%<br>Avg freight: R$ %{customdata[2]}<extra></extra>"))
f.update_xaxes(range=[3, 4.5], title="avg stars")
figs.append(style(f, "Lowest-rated big categories (1,000+ orders)"))

# 6. payment mix
p = pd.read_csv(SQL / "q08_payment_mix.csv").sort_values("share_pct")
f = go.Figure(go.Bar(y=p.payment_type, x=p.share_pct, orientation="h", marker_color=BLUE,
                     text=p.share_pct.map("{:.1f}%".format), textposition="outside", textfont=dict(color=INK),
                     customdata=p[["avg_paid_brl", "avg_installments"]],
                     hovertemplate="%{y}<br>Share: %{x}%<br>Avg paid: R$ %{customdata[0]}"
                                   "<br>Avg instalments: %{customdata[1]}<extra></extra>"))
f.update_xaxes(range=[0, 90], ticksuffix="%")
figs.append(style(f, "Payment method share of orders"))

charts = [fg.to_html(full_html=False, include_plotlyjs=(i == 0), default_width="100%",
                      config={"displayModeBar": False, "responsive": True})
          for i, fg in enumerate(figs)]

ld = ins["late_delivery"]
tiles = [
    ("Delivered orders", f"{int(kpi.delivered_orders):,}", "Sep 2016 – Aug 2018"),
    ("Revenue", f"R$ {kpi.revenue_brl/1e6:.1f} M", "product value, excl. freight"),
    ("Avg order value", f"R$ {kpi.avg_order_value_brl:.0f}", ""),
    ("Late deliveries", f"{kpi.late_pct}%", f"but {ld['late_pct_of_1_2_star_reviews']}% of 1–2★ reviews"),
    ("Avg review", f"{kpi.avg_review_score:.2f} ★", f"{ld['avg_review_if_all_on_time']} if all on time"),
    ("Repeat customers", f"{pd.read_csv(SQL / 'q07_repeat_customers.csv').repeat_rate_pct.iloc[0]}%", "bought more than once"),
]
tile_html = "".join(f'<div class="tile"><div class="lbl">{a}</div><div class="val">{b}</div><div class="sub">{c}</div></div>'
                    for a, b, c in tiles)

html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Olist E-Commerce Performance Dashboard</title>
<style>
 body {{ margin:0; background:#f3f3f1; font-family:Inter,"Segoe UI",Arial,sans-serif; color:{INK}; }}
 header {{ padding:28px 32px 8px; }}
 h1 {{ margin:0; font-size:24px; }}
 header p {{ margin:6px 0 0; color:{MUTED}; font-size:14px; }}
 .tiles {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; padding:16px 32px; }}
 .tile {{ background:{SURFACE}; border-radius:10px; padding:14px 16px; border:1px solid #e6e6e3; }}
 .lbl {{ font-size:12px; color:{MUTED}; text-transform:uppercase; letter-spacing:.04em; }}
 .val {{ font-size:26px; font-weight:700; margin-top:4px; }}
 .sub {{ font-size:12px; color:{MUTED}; margin-top:2px; min-height:14px; }}
 .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(460px,1fr)); gap:12px; padding:0 32px 16px; }}
 .card {{ min-width:0; overflow:hidden; background:{SURFACE}; border-radius:10px; padding:8px 12px; border:1px solid #e6e6e3; }}
 .card.wide {{ grid-column:1 / -1; }}
 .takeaways {{ margin:0 32px 32px; background:{SURFACE}; border-radius:10px; padding:16px 24px; border:1px solid #e6e6e3; }}
 .takeaways h2 {{ font-size:16px; margin:4px 0 8px; }}
 .takeaways li {{ margin:6px 0; font-size:14px; line-height:1.45; }}
</style></head><body>
<header><h1>Olist E-Commerce Performance Dashboard</h1>
<p>Brazilian marketplace, ~100k orders (2016–2018). Source: Olist public dataset. Built with SQL (SQLite) + Python.</p></header>
<section class="tiles">{tile_html}</section>
<section class="grid">{''.join(f'<div class="card{" wide" if i == 0 else ""}">{c}</div>' for i, c in enumerate(charts))}</section>
<section class="takeaways"><h2>Key takeaways</h2><ul>
<li><b>Late delivery is the #1 driver of bad reviews.</b> Only {kpi.late_pct}% of orders arrive late, yet they make up {ld['late_pct_of_1_2_star_reviews']}% of all 1–2 star reviews. Late orders average {ld['avg_review_late']}★ vs {ld['avg_review_on_time']}★ on time.</li>
<li><b>The North-East is under-served.</b> States like MA, CE and BA see 14–20% late rates and 19–22 day deliveries, vs 6% / 9 days in SP — and pay 20–26% of product price in freight vs 14% in SP.</li>
<li><b>Customers rarely come back.</b> Only ~3% of customers ever place a second order, so growth depends almost entirely on new-customer acquisition.</li>
<li><b>Revenue is concentrated.</b> {ins['seller_concentration']['pct_of_sellers_for_80pct_revenue']}% of sellers generate 80% of revenue; the top 10 categories are ~62%.</li>
<li><b>Office furniture</b> is the lowest-rated big category (3.64★) with the highest freight (~R$ 41/item) — a candidate for a seller/logistics review.</li>
</ul></section>
</body></html>"""
(OUT / "dashboard.html").write_text(html, encoding="utf-8")
print("wrote", OUT / "dashboard.html")

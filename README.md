# E-Commerce Delivery & Customer Experience Analysis (Olist, Brazil)

An end-to-end data analyst project: **data cleaning → SQL analysis → Python deep dive → interactive dashboard → business recommendations**, on ~100,000 real orders from Olist, a Brazilian online marketplace (2016–2018).

**Business question:** *What is hurting customer satisfaction, and where should the business act first?*

![dashboard](outputs/charts/delay_vs_review.png)
## Power BI dashboard

![Power BI dashboard](powerbi/dashboard.png)

Built in Power BI Desktop (`powerbi/olist_dashboard.pbix`, PDF export in the same folder):

- **Power Query:** typed columns, added a `delivery_bucket` column (M language)
- **Data model:** star schema – `Dates` → `orders` → `order_items`, with a DAX date table marked as the date table
- **DAX measures:** Delivered Orders, Revenue, Avg Order Value, Late %, Avg Review, Avg Delivery Days (using `CALCULATE` and `DIVIDE`)
- **Visuals:** KPI cards, monthly revenue, review score by delivery timing, late % by state, top 10 categories (Top N filter), payment mix
- **Interactivity:** state, category and date-range slicers; conditional formatting highlights problem areas in red
- Every number was cross-checked against the SQL results



## Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Late delivery is the #1 driver of bad reviews.** Only 8.1% of delivered orders arrive late, yet they make up **33.8% of all 1–2★ reviews**. | Late orders average **2.57★** vs **4.29★** on time; 7+ days late → 78% of reviews are 1–2★ (Q5) |
| 2 | **The North-East is under-served.** MA, CE, BA have **14–20% late rates** and ~20-day deliveries vs **5.9% / 8.8 days in São Paulo**. | Q6. They also pay 20–26% of product price in freight vs 14% in SP (Q12) |
| 3 | **Customers rarely return.** Only **3.0%** of customers ever order twice; month-1 retention is ~0.5%. | Q7, cohort table in `outputs/cohort_retention.csv` |
| 4 | **Revenue is concentrated.** **17.9% of sellers** generate 80% of revenue; the top 10 of ~70 categories make 62%. | Pareto chart, Q3 |
| 5 | **Office furniture** is the worst-rated big category (**3.64★**) and has the highest freight (~R$41/item). | Q4 |
| 6 | Black Friday (Nov 2017) was the biggest month: **+52% revenue MoM**. Credit card = 77% of orders, avg 3.5 instalments. | Q2, Q8 |

**What-if:** if late orders were rated like on-time orders, the average review would rise from **4.16 → 4.29**.

## Recommendations

1. **Fix delivery estimates and carriers in the North-East first** – biggest late-rate gap, and late delivery is the main cause of 1–2★ reviews.
2. **Proactive "your order is delayed" messages** + a small voucher when an order passes its estimated date – targets the 4–7 day late bucket where reviews collapse (2.32★).
3. **Launch a retention programme** (second-order coupon, email re-engagement) – 97% of customers buy once.
4. **Seller performance scorecards** – monitor late rate and review score for the top-revenue sellers (seller #5 by revenue averages 3.50★).
5. **Review office-furniture logistics** (bulky items, high freight, lowest rating).

---

## Data

[Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) – 8 related tables (orders, items, payments, reviews, customers, sellers, products, category translation).

```
orders ─┬─ order_items ── products ── category_translation
        │        └─────── sellers
        ├─ payments
        ├─ reviews
        └─ customers
```

## Data cleaning (`src/01_clean.py` → `outputs/data_quality_report.md`)

Issues found and how they were handled:

- 8 orders marked *delivered* with no delivery date → excluded from delivery metrics
- 166 orders "handed to carrier" **before** they were purchased → carrier date set to NULL
- 610 products with no category → `unknown`; 2 categories missing from the translation table → translated manually
- Misspelt columns `product_name_lenght` → `product_name_length`
- 547 orders with more than one review → kept the latest per order
- 3 payments with type `not_defined` → dropped
- `customer_id` is **per order**; the real person is `customer_unique_id` (96,096 people vs 99,441 IDs) → used for repeat-customer analysis
- Partial months (2016, Sep–Oct 2018) excluded from trend charts
- **Join fan-out:** an order with 3 items appears 3 times after joining `order_items`. Order-level metrics (review, late %) are computed after collapsing to one row per order, otherwise multi-item orders are over-weighted.

## SQL analysis (`sql/analysis.sql`)

12 business questions using **CTEs, JOINs, CASE, GROUP BY/HAVING and window functions** (`LAG`, `SUM() OVER`, `DENSE_RANK`, `ROW_NUMBER() OVER (PARTITION BY …)`):

| Query | Question | Techniques |
|---|---|---|
| Q1 | Headline KPIs | CTE, multi-table JOIN |
| Q2 | Monthly revenue + MoM growth + running total | `LAG`, cumulative `SUM() OVER` |
| Q3 | Top 10 categories and share of revenue | `SUM() OVER ()` for % of total |
| Q4 | Worst-rated big categories | fan-out fix, `HAVING` |
| Q5 | Delivery delay vs review score | `CASE` bucketing |
| Q6 | Late rate by state | conditional aggregation |
| Q7 | Repeat-customer rate | CTE on `customer_unique_id` |
| Q8 | Payment mix | pivot with `MAX(CASE…)` |
| Q9 | Top sellers ranked | `DENSE_RANK` |
| Q10 | #1 category in each state | `ROW_NUMBER() OVER (PARTITION BY)` |
| Q11 | Orders by weekday | `strftime` |
| Q12 | Freight burden by state | ratio of sums |

## Python analysis (`src/03_analysis.py`)
Share of bad reviews caused by late delivery, what-if scenario, seller Pareto (80/20), monthly cohort retention table, static charts in `outputs/charts/`.

## Dashboard (`outputs/dashboard.html`)
One-page interactive dashboard (Plotly): KPI tiles, monthly revenue, delay vs review, late rate by state, top categories, lowest-rated categories, payment mix, and written takeaways. Open the file in any browser – hover over bars for details.

---

## How to run

```bash
pip install -r requirements.txt

# get the data (either Kaggle link above, or:)
git clone --depth 1 https://github.com/olist/work-at-olist-data.git
mkdir -p data/raw && cp work-at-olist-data/datasets/*.csv data/raw/

python src/01_clean.py      # quality report + data/olist.db
python src/02_run_sql.py    # 12 SQL answers -> outputs/sql/*.csv
python src/03_analysis.py   # deep dive + charts
python src/04_dashboard.py  # outputs/dashboard.html
python src/05_export_powerbi.py  # data/powerbi/*.csv for the Power BI version
```

## Project structure
```
├── data/raw/                 # CSVs (not committed – see "How to run")
├── sql/analysis.sql          # 12 business questions
├── src/01_clean.py           # data quality audit + cleaning + SQLite load
├── src/02_run_sql.py         # runs every SQL query, saves results
├── src/03_analysis.py        # pandas deep dive + charts
├── src/04_dashboard.py       # builds the interactive dashboard
├── src/05_export_powerbi.py  # clean CSVs for Power BI
├── powerbi/                  # olist_dashboard.pbix + screenshot (add yours)
└── outputs/                  # report, query results, charts, dashboard
```

## Limitations
- Data covers 2016–2018 and one marketplace; findings are correlations (late delivery and low reviews move together; a controlled test would be needed to prove the size of the effect).
- Revenue = product price only (freight excluded).
- ~3% of delivered orders have no review and are left out of review metrics.

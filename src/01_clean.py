"""
Step 1 - Data quality audit + cleaning + load into SQLite.

Input : data/raw/*.csv   (Olist Brazilian E-Commerce public dataset, ~100k orders, 2016-2018)
Output: data/olist.db               (clean SQLite database, one table per entity)
        outputs/data_quality_report.md

Run from the project root:  python src/01_clean.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "olist.db"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

report = ["# Data Quality Report\n"]


def log(line=""):
    print(line)
    report.append(line)


def load(name, **kw):
    return pd.read_csv(RAW / f"{name}.csv", **kw)


# ---------------------------------------------------------------- load
orders = load("olist_orders_dataset")
items = load("olist_order_items_dataset")
payments = load("olist_order_payments_dataset")
reviews = load("olist_order_reviews_dataset")
customers = load("olist_customers_dataset", dtype={"customer_zip_code_prefix": str})
sellers = load("olist_sellers_dataset", dtype={"seller_zip_code_prefix": str})
products = load("olist_products_dataset")
cat_tr = load("product_category_name_translation", encoding="utf-8-sig")

tables = dict(orders=orders, order_items=items, payments=payments, reviews=reviews,
              customers=customers, sellers=sellers, products=products)

# ---------------------------------------------------------------- 1. profile
log("## 1. Raw table profile\n")
log("| table | rows | columns | cells null | duplicate rows |")
log("|---|---:|---:|---:|---:|")
for n, df in tables.items():
    log(f"| {n} | {len(df):,} | {df.shape[1]} | {int(df.isna().sum().sum()):,} | {int(df.duplicated().sum()):,} |")

# ---------------------------------------------------------------- 2. orders
log("\n## 2. Orders\n")
date_cols = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
             "order_delivered_customer_date", "order_estimated_delivery_date"]
for c in date_cols:
    orders[c] = pd.to_datetime(orders[c], errors="coerce")

log("Order status mix: " + ", ".join(f"{k}={v:,}" for k, v in orders.order_status.value_counts().items()))

bad = orders.order_status.eq("delivered") & orders.order_delivered_customer_date.isna()
log(f"- 'delivered' orders with no delivery date: **{bad.sum()}** -> flagged, excluded from delivery-time metrics")

bad2 = orders.order_delivered_customer_date < orders.order_purchase_timestamp
log(f"- delivered *before* purchase (impossible): **{bad2.sum()}**")

bad3 = orders.order_delivered_carrier_date < orders.order_purchase_timestamp
log(f"- handed to carrier before purchase (impossible): **{bad3.sum()}** -> carrier date set to NULL")
orders.loc[bad3, "order_delivered_carrier_date"] = pd.NaT

# derived columns used everywhere downstream
orders["is_delivered"] = (orders.order_status.eq("delivered") & orders.order_delivered_customer_date.notna()).astype(int)
d = orders.is_delivered.eq(1)
orders.loc[d, "delivery_days"] = (orders.order_delivered_customer_date - orders.order_purchase_timestamp)[d].dt.total_seconds() / 86400
orders.loc[d, "delay_days"] = (orders.order_delivered_customer_date - orders.order_estimated_delivery_date)[d].dt.total_seconds() / 86400
orders.loc[d, "is_late"] = (orders.delay_days > 0).astype(int)[d]
orders["purchase_month"] = orders.order_purchase_timestamp.dt.to_period("M").astype(str)

# The dataset tails off: first months (2016) and last months (Sep/Oct 2018) are partial.
monthly = orders.groupby("purchase_month").size()
thin = monthly[monthly < 500]
log(f"- months with < 500 orders (partial collection periods): {', '.join(thin.index)} -> excluded from trend charts")

# ---------------------------------------------------------------- 3. products
log("\n## 3. Products\n")
products = products.rename(columns={"product_name_lenght": "product_name_length",
                                    "product_description_lenght": "product_description_length"})
log("- fixed misspelt columns `*_lenght` -> `*_length`")
log(f"- products with no category: **{products.product_category_name.isna().sum()}** -> labelled 'unknown'")
untranslated = set(products.product_category_name.dropna()) - set(cat_tr.product_category_name)
log(f"- categories missing from translation table: {sorted(untranslated)} -> translated manually")
manual = pd.DataFrame({"product_category_name": ["pc_gamer", "portateis_cozinha_e_preparadores_de_alimentos"],
                       "product_category_name_english": ["pc_gamer", "portable_kitchen_food_preparers"]})
cat_tr = pd.concat([cat_tr, manual]).drop_duplicates("product_category_name")
products = products.merge(cat_tr, on="product_category_name", how="left")
products["category"] = products.product_category_name_english.fillna("unknown")
products = products.drop(columns=["product_category_name_english"])
w0 = (products.product_weight_g == 0).sum()
log(f"- products with weight = 0 g: **{w0}** -> set to NULL")
products.loc[products.product_weight_g == 0, "product_weight_g"] = None

# ---------------------------------------------------------------- 4. payments
log("\n## 4. Payments\n")
nd = payments.payment_type.eq("not_defined").sum()
log(f"- payment_type 'not_defined': **{nd}** rows -> dropped")
payments = payments[payments.payment_type.ne("not_defined")]
z = payments.payment_value.eq(0).sum()
log(f"- payments of value 0 (vouchers): **{z}** -> kept, all are voucher payments")
log(f"- orders paid in more than one part: **{(payments.groupby('order_id').size() > 1).sum():,}** -> aggregate before joining (avoid fan-out)")

# ---------------------------------------------------------------- 5. reviews
log("\n## 5. Reviews\n")
log(f"- duplicate review_id values: **{reviews.review_id.duplicated().sum()}**")
multi = reviews.groupby("order_id").size()
log(f"- orders with more than one review: **{(multi > 1).sum()}** -> keep the latest review per order")
reviews["review_creation_date"] = pd.to_datetime(reviews.review_creation_date)
reviews["review_answer_timestamp"] = pd.to_datetime(reviews.review_answer_timestamp)
reviews = (reviews.sort_values("review_answer_timestamp")
                  .drop_duplicates("order_id", keep="last"))
log(f"- reviews without comment text: **{reviews.review_comment_message.isna().mean():.0%}** (normal, the comment is optional)")

# ---------------------------------------------------------------- 6. customers / sellers
log("\n## 6. Customers & sellers\n")
log(f"- customer_id rows: {customers.customer_id.nunique():,}; real people (customer_unique_id): "
    f"**{customers.customer_unique_id.nunique():,}** -> customer_id is per-order, use customer_unique_id for repeat-purchase analysis")
for df, col in [(customers, "customer_city"), (sellers, "seller_city")]:
    df[col] = df[col].str.strip().str.lower()   # defensive normalisation (no changes needed on this snapshot)

# ---------------------------------------------------------------- 7. referential integrity
log("\n## 7. Referential integrity\n")
log(f"- order_items whose order_id is not in orders: {(~items.order_id.isin(orders.order_id)).sum()}")
log(f"- orders with no items: **{(~orders.order_id.isin(items.order_id)).sum()}** (mostly unavailable/canceled)")
log(f"- orders with no payment: {(~orders.order_id.isin(payments.order_id)).sum()}")

# ---------------------------------------------------------------- write
items["shipping_limit_date"] = pd.to_datetime(items.shipping_limit_date)
clean = dict(orders=orders, order_items=items, payments=payments, reviews=reviews,
             customers=customers, sellers=sellers, products=products)
if DB.exists():
    DB.unlink()
with sqlite3.connect(DB) as con:
    for n, df in clean.items():
        df.to_sql(n, con, index=False)
    con.executescript("""
        CREATE INDEX ix_orders_id   ON orders(order_id);
        CREATE INDEX ix_orders_cust ON orders(customer_id);
        CREATE INDEX ix_items_order ON order_items(order_id);
        CREATE INDEX ix_items_prod  ON order_items(product_id);
        CREATE INDEX ix_pay_order   ON payments(order_id);
        CREATE INDEX ix_rev_order   ON reviews(order_id);
        CREATE INDEX ix_cust_id     ON customers(customer_id);
        CREATE INDEX ix_prod_id     ON products(product_id);
    """)

log("\n## 8. Output\n")
log(f"Clean tables written to `data/olist.db`: " + ", ".join(f"{n} ({len(df):,})" for n, df in clean.items()))
(OUT / "data_quality_report.md").write_text("\n".join(report), encoding="utf-8")

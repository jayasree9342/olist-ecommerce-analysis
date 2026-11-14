"""
Step 5 - Export two clean, Power BI-ready CSVs from data/olist.db.

  data/powerbi/orders.csv       one row per order (customer, delivery, review, payment, totals)
  data/powerbi/order_items.csv  one row per item  (product category, seller, price, freight)

Run from the project root after step 1:  python src/05_export_powerbi.py
"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "powerbi"
OUT.mkdir(parents=True, exist_ok=True)
con = sqlite3.connect(ROOT / "data" / "olist.db")

orders = pd.read_sql("""
    WITH pay AS (
        SELECT order_id,
               MAX(CASE WHEN payment_sequential = 1 THEN payment_type END) AS payment_type,
               MAX(payment_installments)                                   AS installments,
               SUM(payment_value)                                          AS payment_value
        FROM payments GROUP BY order_id
    ),
    items AS (
        SELECT order_id, COUNT(*) AS item_count,
               SUM(price) AS items_value, SUM(freight_value) AS freight_value
        FROM order_items GROUP BY order_id
    )
    SELECT o.order_id,
           c.customer_unique_id,
           c.customer_city,
           c.customer_state,
           o.order_status,
           date(o.order_purchase_timestamp)              AS purchase_date,
           o.order_purchase_timestamp                    AS purchase_datetime,
           date(o.order_estimated_delivery_date)         AS estimated_delivery_date,
           date(o.order_delivered_customer_date)         AS delivered_date,
           o.is_delivered,
           ROUND(o.delivery_days, 2)                     AS delivery_days,
           ROUND(o.delay_days, 2)                        AS delay_days,
           o.is_late,
           r.review_score,
           pay.payment_type,
           pay.installments,
           ROUND(pay.payment_value, 2)                   AS payment_value,
           items.item_count,
           ROUND(items.items_value, 2)                   AS items_value,
           ROUND(items.freight_value, 2)                 AS freight_value
    FROM orders o
    JOIN customers c    ON c.customer_id = o.customer_id
    LEFT JOIN reviews r ON r.order_id = o.order_id
    LEFT JOIN pay       ON pay.order_id = o.order_id
    LEFT JOIN items     ON items.order_id = o.order_id
""", con)

items = pd.read_sql("""
    SELECT oi.order_id, oi.order_item_id, oi.product_id, p.category,
           oi.seller_id, s.seller_state, oi.price, oi.freight_value
    FROM order_items oi
    JOIN products p ON p.product_id = oi.product_id
    JOIN sellers s  ON s.seller_id  = oi.seller_id
""", con)

orders.to_csv(OUT / "orders.csv", index=False)
items.to_csv(OUT / "order_items.csv", index=False)
print(f"orders.csv      {len(orders):,} rows, {orders.shape[1]} columns")
print(f"order_items.csv {len(items):,} rows, {items.shape[1]} columns")
print("Saved to", OUT)

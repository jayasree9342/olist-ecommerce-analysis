# Data Quality Report

## 1. Raw table profile

| table | rows | columns | cells null | duplicate rows |
|---|---:|---:|---:|---:|
| orders | 99,441 | 8 | 4,908 | 0 |
| order_items | 112,650 | 7 | 0 | 0 |
| payments | 103,886 | 5 | 0 | 0 |
| reviews | 99,224 | 7 | 145,903 | 0 |
| customers | 99,441 | 5 | 0 | 0 |
| sellers | 3,095 | 4 | 0 | 0 |
| products | 32,951 | 9 | 2,448 | 0 |

## 2. Orders

Order status mix: delivered=96,478, shipped=1,107, canceled=625, unavailable=609, invoiced=314, processing=301, created=5, approved=2
- 'delivered' orders with no delivery date: **8** -> flagged, excluded from delivery-time metrics
- delivered *before* purchase (impossible): **0**
- handed to carrier before purchase (impossible): **166** -> carrier date set to NULL
- months with < 500 orders (partial collection periods): 2016-09, 2016-10, 2016-12, 2018-09, 2018-10 -> excluded from trend charts

## 3. Products

- fixed misspelt columns `*_lenght` -> `*_length`
- products with no category: **610** -> labelled 'unknown'
- categories missing from translation table: ['pc_gamer', 'portateis_cozinha_e_preparadores_de_alimentos'] -> translated manually
- products with weight = 0 g: **4** -> set to NULL

## 4. Payments

- payment_type 'not_defined': **3** rows -> dropped
- payments of value 0 (vouchers): **6** -> kept, all are voucher payments
- orders paid in more than one part: **2,961** -> aggregate before joining (avoid fan-out)

## 5. Reviews

- duplicate review_id values: **814**
- orders with more than one review: **547** -> keep the latest review per order
- reviews without comment text: **59%** (normal, the comment is optional)

## 6. Customers & sellers

- customer_id rows: 99,441; real people (customer_unique_id): **96,096** -> customer_id is per-order, use customer_unique_id for repeat-purchase analysis

## 7. Referential integrity

- order_items whose order_id is not in orders: 0
- orders with no items: **775** (mostly unavailable/canceled)
- orders with no payment: 4

## 8. Output

Clean tables written to `data/olist.db`: orders (99,441), order_items (112,650), payments (103,883), reviews (98,673), customers (99,441), sellers (3,095), products (32,951)
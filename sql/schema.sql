-- SQLite staging schema. The Python pipeline performs timezone normalization before analysis.
CREATE TABLE IF NOT EXISTS cleaned_delivered_orders (
  order_id TEXT PRIMARY KEY, customer_id TEXT, store_id TEXT, rider_id TEXT, city TEXT,
  created_at_ist TEXT, status TEXT, gmv REAL, discount REAL, delivery_fee REAL,
  promised_minutes INTEGER, delivered_minutes REAL, hour INTEGER, is_night INTEGER,
  on_time INTEGER, refund_gmv REAL, refunded_gmv_positive REAL, night_enabled INTEGER
);

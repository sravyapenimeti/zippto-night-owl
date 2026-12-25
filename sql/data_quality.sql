-- Data-quality audit queries. Run after python main.py.
-- Before/after values are returned as separate rows so the cleanup is auditable.

SELECT 'raw_rows_before_cleaning' AS check_name, COUNT(*) AS row_count FROM raw_orders
UNION ALL
SELECT 'raw_distinct_order_ids', COUNT(DISTINCT order_id) FROM raw_orders
UNION ALL
SELECT 'duplicate_rows_removed', COUNT(*)-COUNT(DISTINCT order_id) FROM raw_orders
UNION ALL
SELECT 'raw_utc_timestamp_rows', SUM(CASE WHEN substr(trim(created_at),-1)='Z' THEN 1 ELSE 0 END) FROM raw_orders
UNION ALL
SELECT 'raw_distinct_city_labels', COUNT(DISTINCT city) FROM raw_orders
UNION ALL
SELECT 'clean_distinct_city_labels', COUNT(DISTINCT city) FROM cleaned_delivered_orders
UNION ALL
SELECT 'raw_test_rows', SUM(CASE WHEN is_test=1 THEN 1 ELSE 0 END) FROM raw_orders
UNION ALL
SELECT 'clean_delivered_rows_after_test_removal', COUNT(*) FROM cleaned_delivered_orders
UNION ALL
SELECT 'cleaned_delivered_orders', COUNT(*) FROM cleaned_delivered_orders
UNION ALL
SELECT 'refund_rows_retained_separately', COUNT(*) FROM refund_rows
UNION ALL
SELECT 'cancelled_rows_excluded', SUM(CASE WHEN status='CANCELLED' THEN 1 ELSE 0 END) FROM raw_orders;

-- City standardization detail from raw labels to normalized city values.
SELECT city AS raw_city_label, COUNT(*) AS raw_rows
FROM raw_orders
GROUP BY city
ORDER BY raw_rows DESC;

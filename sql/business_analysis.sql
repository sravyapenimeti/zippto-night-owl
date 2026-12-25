-- Zippto Night Owl: SQLite analysis queries
-- Run after python main.py, which creates data/zippto.sqlite and its staging tables.
-- All timestamps in post_launch_costed_orders are ISO-8601 IST strings.

-- Q1. Cleaned delivered orders across all 16 weeks.
SELECT COUNT(*) AS cleaned_delivered_orders
FROM cleaned_delivered_orders;

-- Q2. Net GMV by city since launch, ranked.
SELECT city,
       ROUND(SUM(gmv) - SUM(refunded_gmv_positive), 2) AS net_gmv_inr
FROM cleaned_delivered_orders
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- Q3. Share of delivered orders that are night orders since launch.
SELECT ROUND(100.0 * SUM(CASE WHEN is_night=1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_order_share_pct
FROM cleaned_delivered_orders
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30';

-- Q4. Average GMV/AOV for night and day.
SELECT CASE WHEN is_night=1 THEN 'Night' ELSE 'Day' END AS hour_band,
       ROUND(AVG(gmv), 2) AS average_order_value_inr
FROM cleaned_delivered_orders
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
GROUP BY hour_band;

-- Q5. On-time percentage by night/day.
SELECT CASE WHEN is_night=1 THEN 'Night' ELSE 'Day' END AS hour_band,
       ROUND(100.0 * AVG(CASE WHEN on_time=1 THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM cleaned_delivered_orders
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
GROUP BY hour_band;

-- Q6. Fully loaded contribution margin per order by night/day.
-- store_nights contains every night-enabled store x calendar night, including n_orders=0.
WITH fixed_cost AS (
  SELECT SUM(fixed_cost) AS night_store_cost FROM store_nights
),
bands AS (
  SELECT CASE WHEN is_night=1 THEN 'Night' ELSE 'Day' END AS hour_band,
         COUNT(*) AS orders,
         SUM(net_revenue) AS net_revenue,
         SUM(rider_cost) AS rider_cost,
         SUM(packaging_cost) AS packaging_cost,
         SUM(variable_contribution_before_store) AS variable_contribution
  FROM post_launch_costed_orders
  GROUP BY hour_band
)
SELECT b.hour_band, b.orders, ROUND(b.net_revenue,2) AS net_revenue,
       ROUND(b.rider_cost,2) AS rider_cost, ROUND(b.packaging_cost,2) AS packaging_cost,
       CASE WHEN b.hour_band='Night' THEN ROUND(f.night_store_cost,2) ELSE 0 END AS night_store_cost,
       ROUND((b.variable_contribution - CASE WHEN b.hour_band='Night' THEN f.night_store_cost ELSE 0 END)/b.orders,2)
         AS contribution_margin_per_order
FROM bands b CROSS JOIN fixed_cost f;

-- Q7. City with the most negative night contribution margin per order.
WITH city_night AS (
  SELECT city, COUNT(*) AS night_orders, SUM(variable_contribution_before_store) AS variable_contribution
  FROM post_launch_costed_orders WHERE is_night=1 GROUP BY city
),
city_fixed AS (
  SELECT city, SUM(fixed_cost) AS night_store_cost
  FROM store_nights GROUP BY city
)
SELECT n.city,
       ROUND((n.variable_contribution-COALESCE(f.night_store_cost,0))/n.night_orders,2) AS night_contribution_per_order
FROM city_night n LEFT JOIN city_fixed f USING(city)
ORDER BY night_contribution_per_order ASC
LIMIT 1;

-- Q8. Night repeat rate among customers with at least one night order.
WITH night_counts AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM cleaned_delivered_orders
  WHERE created_at_ist >= '2026-09-28 00:00:00+05:30' AND is_night=1
  GROUP BY customer_id
)
SELECT ROUND(100.0 * AVG(CASE WHEN night_orders>=2 THEN 1.0 ELSE 0.0 END),2) AS night_repeat_rate_pct
FROM night_counts;

-- Q9. Refund rate (refund GMV / GMV) for night/day.
SELECT CASE WHEN is_night=1 THEN 'Night' ELSE 'Day' END AS hour_band,
       ROUND(100.0*SUM(refunded_gmv_positive)/SUM(gmv),2) AS refund_rate_pct
FROM cleaned_delivered_orders
WHERE created_at_ist >= '2026-09-28 00:00:00+05:30'
GROUP BY hour_band;

-- Q10. Duplicate raw order rows removed.
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed
FROM raw_orders;

-- Q11. Raw rows stamped in UTC (Z suffix).
SELECT SUM(CASE WHEN substr(trim(created_at),-1)='Z' THEN 1 ELSE 0 END) AS utc_stamped_raw_rows
FROM raw_orders;

-- Q12. Night orders per assigned user and treatment lift.
WITH assigned AS (
  SELECT customer_id, experiment_group
  FROM experiment_assignment
  GROUP BY customer_id, experiment_group
),
night_counts AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM post_launch_costed_orders
  WHERE is_night=1
  GROUP BY customer_id
),
rates AS (
  SELECT a.experiment_group,
         COUNT(DISTINCT a.customer_id) AS assigned_users,
         SUM(COALESCE(n.night_orders,0)) AS night_orders,
         1.0*SUM(COALESCE(n.night_orders,0))/COUNT(DISTINCT a.customer_id) AS night_orders_per_assigned_user
  FROM assigned a LEFT JOIN night_counts n USING(customer_id)
  GROUP BY a.experiment_group
)
SELECT experiment_group, assigned_users, night_orders,
       ROUND(night_orders_per_assigned_user,6) AS night_orders_per_assigned_user,
       ROUND(100.0 * (
         MAX(CASE WHEN experiment_group='free_delivery' THEN night_orders_per_assigned_user END) OVER ()
         / NULLIF(MAX(CASE WHEN experiment_group='control' THEN night_orders_per_assigned_user END) OVER (),0) - 1
       ),2) AS free_delivery_lift_pct
FROM rates;

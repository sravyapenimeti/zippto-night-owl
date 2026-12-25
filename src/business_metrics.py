import pandas as pd
import numpy as np
from config import LAUNCH_IST

LAUNCH = pd.Timestamp(LAUNCH_IST, tz="Asia/Kolkata")

def since_launch(orders):
    return orders[orders["created_at_ist"] >= LAUNCH].copy()

def build_answer_table(all_orders, costed, store_dates, raw_utc_rows, duplicate_rows_removed):
    d = since_launch(all_orders)
    c = costed.copy()
    c = c[c["created_at_ist"] >= LAUNCH]
    rows = []
    def add(q, answer, query):
        rows.append({"question": q, "answer": answer, "query": query})

    add(1, f"{len(all_orders):,}", "SELECT COUNT(*) FROM cleaned_delivered_orders;")
    city = d.groupby("city").agg(gmv=("gmv","sum"), refunds=("refunded_gmv_positive","sum")).assign(net_gmv=lambda x:x.gmv-x.refunds).sort_values("net_gmv",ascending=False)
    add(2, "; ".join(f"{k}: ₹{v:,.2f}" for k,v in city["net_gmv"].items()),
        "SELECT city, SUM(gmv)-SUM(refunded_gmv_positive) AS net_gmv FROM cleaned_delivered_orders WHERE created_at_ist >= '2026-09-28 00:00:00+05:30' GROUP BY city ORDER BY net_gmv DESC;")
    night_share = 100*d["is_night"].mean() if len(d) else np.nan
    add(3, f"{night_share:.2f}%", "SELECT 100.0*SUM(CASE WHEN is_night THEN 1 ELSE 0 END)/COUNT(*) FROM post_launch_delivered_orders;")
    av = d.groupby(d["is_night"].map({True:"Night",False:"Day"}))["gmv"].mean()
    add(4, "; ".join(f"{k}: ₹{v:,.2f}" for k,v in av.items()), "SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END, AVG(gmv) FROM post_launch_delivered_orders GROUP BY 1;")
    ot = d.groupby(d["is_night"].map({True:"Night",False:"Day"}))["on_time"].mean()*100
    add(5, "; ".join(f"{k}: {v:.2f}%" for k,v in ot.items()), "SELECT CASE WHEN is_night=1 THEN 'Night' ELSE 'Day' END AS hour_band, 100.0*AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) FROM cleaned_delivered_orders WHERE created_at_ist >= '2026-09-28 00:00:00+05:30' GROUP BY is_night;")
    # Contribution calculation is generated in the costed dataset and includes all store-night fixed costs.
    margin = []
    for band in ["Night","Day"]:
        f = c[c["is_night"].eq(band=="Night")]
        fixed = store_dates["fixed_cost"].sum() if band=="Night" else 0.0
        total = f["variable_contribution_before_store"].sum()-fixed
        margin.append((band,total/len(f) if len(f) else np.nan))
    add(6, "; ".join(f"{k}: ₹{v:,.2f}/order" for k,v in margin),
        "SELECT (SUM(variable_contribution_before_store)-CASE WHEN is_night=1 THEN (SELECT SUM(fixed_cost) FROM store_nights) ELSE 0 END)/COUNT(*) FROM post_launch_costed_orders GROUP BY is_night;")
    city_margin = []
    for city_name, f in c[c["is_night"]].groupby("city"):
        fixed = store_dates.loc[store_dates["city"].eq(city_name), "fixed_cost"].sum()
        cm = (f["variable_contribution_before_store"].sum()-fixed)/len(f)
        city_margin.append((city_name,cm))
    worst = min(city_margin,key=lambda x:x[1]) if city_margin else ("N/A",np.nan)
    add(7, f"{worst[0]}: ₹{worst[1]:,.2f}/night order", "WITH city_night AS (SELECT city, COUNT(*) n, SUM(variable_contribution_before_store) v FROM post_launch_costed_orders WHERE is_night=1 GROUP BY city), city_fixed AS (SELECT city, SUM(fixed_cost) f FROM store_nights GROUP BY city) SELECT city, (v-COALESCE(f,0))/n FROM city_night LEFT JOIN city_fixed USING(city) ORDER BY 2 LIMIT 1;")
    night_counts = d[d["is_night"]].groupby("customer_id").size()
    repeat = 100*(night_counts.ge(2).mean()) if len(night_counts) else np.nan
    add(8, f"{repeat:.2f}%", "WITH n AS (SELECT customer_id, COUNT(*) c FROM post_launch_delivered_orders WHERE is_night=1 GROUP BY customer_id) SELECT 100.0*AVG(CASE WHEN c>=2 THEN 1.0 ELSE 0 END) FROM n;")
    refund = d.groupby(d["is_night"].map({True:"Night",False:"Day"})).agg(gmv=("gmv","sum"),refunded=("refunded_gmv_positive","sum"))
    refund["rate"] = 100*refund["refunded"]/refund["gmv"]
    add(9, "; ".join(f"{k}: {v:.2f}%" for k,v in refund["rate"].items()), "SELECT CASE WHEN is_night=1 THEN 'Night' ELSE 'Day' END AS hour_band, 100.0*SUM(refunded_gmv_positive)/SUM(gmv) FROM cleaned_delivered_orders WHERE created_at_ist >= '2026-09-28 00:00:00+05:30' GROUP BY is_night;")
    add(10, f"{duplicate_rows_removed:,}", "SELECT COUNT(*)-COUNT(DISTINCT order_id) FROM raw_orders;")
    add(11, f"{raw_utc_rows:,}", "SELECT COUNT(*) FROM raw_orders WHERE created_at LIKE '%Z';")
    add(12, "See experiment_summary.csv and experiment_effects.csv for free-delivery and control rates, lift, confidence intervals and significance.", "WITH n AS (SELECT customer_id, COUNT(*) AS night_orders FROM post_launch_costed_orders WHERE is_night=1 GROUP BY customer_id) SELECT a.experiment_group, SUM(COALESCE(n.night_orders,0))*1.0/COUNT(DISTINCT a.customer_id) AS night_orders_per_assigned_user FROM experiment_assignment a LEFT JOIN n USING(customer_id) GROUP BY a.experiment_group;")
    return pd.DataFrame(rows), city.reset_index()


def night_user_day_behavior(orders, assignment):
    """Descriptive bonus: compare daytime ordering among assigned night users and non-night users."""
    d=since_launch(orders)
    user=d.groupby("customer_id").agg(
        night_orders=("is_night","sum"),
        total_orders=("order_id","size"),
        day_orders=("is_night",lambda x:int((~x).sum())),
        day_gmv=("gmv",lambda x:float(x[~d.loc[x.index,"is_night"]].sum()))
    ).reset_index()
    assigned=assignment[["customer_id"]].drop_duplicates("customer_id").merge(user,on="customer_id",how="left")
    for col in ["night_orders","total_orders","day_orders","day_gmv"]:
        assigned[col]=assigned[col].fillna(0)
    assigned["cohort"]=np.where(assigned["night_orders"]>0,"Night users","No night order")
    out=assigned.groupby("cohort").agg(
        assigned_users=("customer_id","nunique"),
        users_with_day_order=("day_orders",lambda x:int((x>0).sum())),
        day_orders=("day_orders","sum"),
        day_gmv=("day_gmv","sum")
    ).reset_index()
    out["day_orderer_rate_pct"]=100*out["users_with_day_order"]/out["assigned_users"]
    out["day_orders_per_assigned_user"]=out["day_orders"]/out["assigned_users"]
    out["day_aov_inr"]=np.where(out["day_orders"]>0,out["day_gmv"]/out["day_orders"],np.nan)
    return out

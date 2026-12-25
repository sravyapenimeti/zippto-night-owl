import pandas as pd
import numpy as np

def attach_costs(orders, stores, costs, rider_costs):
    d = orders.copy()
    rider_map = rider_costs.set_index("hour")["rider_cost_per_order"].to_dict()
    d["rider_cost"] = d["hour"].map(rider_map).fillna(0.0)
    d["packaging_cost"] = float(costs["packaging_cost_per_order"])
    d["goods_margin_rate"] = float(costs["gross_margin_on_goods"])
    # Refund rows reverse the goods gross-margin contribution on the refunded GMV.
    # Refunds have zero delivery_fee/discount in the supplied source.
    d["net_revenue"] = (
        (d["gmv"] - d["discount"] - d["refunded_gmv_positive"]) * d["goods_margin_rate"]
        + d["delivery_fee"]
    )
    d["variable_contribution_before_store"] = d["net_revenue"] - d["rider_cost"] - d["packaging_cost"]

    launch = pd.Timestamp("2026-09-28", tz="Asia/Kolkata")
    d = d[d["created_at_ist"] >= launch].copy()

    # Store-night fixed cost is charged once for every enabled store and calendar night,
    # including enabled store-nights with zero delivered orders.
    night = d[d["is_night"] & d["night_enabled"]].copy()
    if len(night):
        night["service_date"] = night["created_at_ist"].dt.date
        order_counts = night.groupby(["store_id", "service_date"]).size().rename("orders_in_store_night")
        night = night.join(order_counts, on=["store_id", "service_date"])
        night["store_cost_allocated"] = float(costs["night_store_cost_per_store_per_night_inr"]) / night["orders_in_store_night"]
    else:
        night["store_cost_allocated"] = pd.Series(dtype=float)
    d["store_cost_allocated"] = 0.0
    if len(night):
        d.loc[night.index, "store_cost_allocated"] = night["store_cost_allocated"]

    # Include zero-order store-nights in total costs. Calendar nights run from launch through
    # the final date present in the cleaned post-launch dataset.
    end_date = d["created_at_ist"].max().date() if len(d) else launch.date()
    dates = pd.date_range(launch.normalize(), pd.Timestamp(end_date, tz="Asia/Kolkata"), freq="D")
    enabled_stores = stores.loc[stores["night_enabled"].astype(bool), "store_id"].nunique()
    total_store_nights = enabled_stores * len(dates)
    total_fixed_store_cost = total_store_nights * float(costs["night_store_cost_per_store_per_night_inr"])
    observed_night_store_nights = d.loc[d["is_night"] & d["night_enabled"], ["store_id"]].drop_duplicates().shape[0]
    # Calculate costs at store-date grain, including empty store-nights.
    store_dates = pd.MultiIndex.from_product(
        [stores.loc[stores["night_enabled"].astype(bool), "store_id"].unique(), dates.date],
        names=["store_id", "service_date"]
    ).to_frame(index=False)
    actual = d[d["is_night"] & d["night_enabled"]].copy()
    actual["service_date"] = actual["created_at_ist"].dt.date
    counts = actual.groupby(["store_id", "service_date"]).size().rename("n_orders").reset_index()
    store_dates = store_dates.merge(counts, on=["store_id", "service_date"], how="left")
    store_dates = store_dates.merge(stores[["store_id", "city"]].drop_duplicates("store_id"), on="store_id", how="left")
    store_dates["n_orders"] = store_dates["n_orders"].fillna(0).astype(int)
    store_dates["fixed_cost"] = float(costs["night_store_cost_per_store_per_night_inr"])
    total_fixed_store_cost = store_dates["fixed_cost"].sum()
    d["contribution_before_fixed_store"] = d["variable_contribution_before_store"]
    return d, store_dates, total_fixed_store_cost

def margin_summary(costed, store_dates):
    rows = []
    for band, frame in costed.groupby(costed["is_night"].map({True:"Night",False:"Day"})):
        n = len(frame)
        fixed = store_dates["fixed_cost"].sum() if band == "Night" else 0.0
        # All store-night fixed cost is included in night economics, even empty store-nights.
        total = frame["variable_contribution_before_store"].sum() - fixed
        rows.append({"hour_band": band, "orders": n, "net_revenue": frame["net_revenue"].sum(),
                     "rider_cost": frame["rider_cost"].sum(), "packaging_cost": frame["packaging_cost"].sum(),
                     "night_store_cost": fixed, "total_contribution": total,
                     "contribution_margin_per_order": total/n if n else np.nan})
    return pd.DataFrame(rows)

def city_hour_margin(costed, store_dates):
    out = costed.copy()
    out["hour_band"] = np.where(out["is_night"], "Night", "Day")
    result = out.groupby(["city","hour_band"]).agg(
        orders=("order_id","size"), net_revenue=("net_revenue","sum"),
        rider_cost=("rider_cost","sum"), packaging_cost=("packaging_cost","sum"),
        variable_contribution=("variable_contribution_before_store","sum")
    ).reset_index()
    # Allocate fixed store cost to city by store ownership, and include zero-order store-nights.
    sd = store_dates.copy()
    fixed_city = sd.groupby("city")["fixed_cost"].sum().to_dict()
    result["night_store_cost"] = result.apply(lambda r: fixed_city.get(r["city"],0) if r["hour_band"]=="Night" else 0, axis=1)
    result["contribution_margin"] = result["variable_contribution"] - result["night_store_cost"]
    result["contribution_margin_per_order"] = result["contribution_margin"] / result["orders"]
    return result

import pandas as pd
import numpy as np

CITY_MAP = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}

def normalize_city(value):
    key = str(value).strip().lower()
    return CITY_MAP.get(key, str(value).strip().title())

def parse_created_at(row):
    """
    app timestamps are naive IST; legacy_pos timestamps carry Z and are UTC.
    Return timezone-aware Asia/Kolkata timestamps.
    """
    raw = str(row["created_at"]).strip()
    source = str(row.get("source_system", "")).strip().lower()
    if raw.endswith(("Z", "z")) or source == "legacy_pos":
        ts = pd.to_datetime(raw, utc=True, errors="coerce")
        return ts.tz_convert("Asia/Kolkata") if pd.notna(ts) else pd.NaT
    ts = pd.to_datetime(raw, errors="coerce")
    if pd.isna(ts):
        return pd.NaT
    if ts.tzinfo is None:
        return ts.tz_localize("Asia/Kolkata")
    return ts.tz_convert("Asia/Kolkata")

def clean_data(raw_orders, stores):
    df = raw_orders.copy()
    audit = []
    audit.append({"step": "Raw order rows", "rows": len(df), "action": "Input"})
    raw_utc_rows = int(df["created_at"].astype(str).str.endswith(("Z", "z")).sum())
    raw_test_rows = int(df["is_test"].fillna(False).astype(bool).sum())

    city_values_before = int(df["city"].nunique())
    df["city_raw"] = df["city"]
    df["city"] = df["city"].map(normalize_city)
    city_fixed = int((df["city_raw"].astype(str).str.strip() != df["city"]).sum())
    city_values_after = int(df["city"].nunique())
    audit.append({"step": "Distinct city labels before", "rows": city_values_before, "action": "Raw city spellings"})
    audit.append({"step": "City rows standardized", "rows": city_fixed, "action": "Mapped aliases/case/whitespace to canonical city"})
    audit.append({"step": "Distinct city labels after", "rows": city_values_after, "action": "Canonical city labels"})

    # Vectorized parsing is much faster on the 340k-row source.
    df["created_at_ist"] = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]")
    legacy = df["source_system"].astype(str).str.lower().eq("legacy_pos") | df["created_at"].astype(str).str.endswith(("Z", "z"))
    audit.append({"step": "UTC-stamped raw timestamps", "rows": raw_utc_rows, "action": "Converted from UTC to Asia/Kolkata (IST)"})
    audit.append({"step": "Naive app timestamps treated as IST", "rows": int((~legacy).sum()), "action": "Localized to Asia/Kolkata without shifting wall-clock time"})
    utc_values = pd.to_datetime(df.loc[legacy, "created_at"], utc=True, errors="coerce")
    df.loc[legacy, "created_at_ist"] = utc_values
    app_values = pd.to_datetime(df.loc[~legacy, "created_at"], errors="coerce")
    app_utc = app_values.dt.tz_localize("Asia/Kolkata", ambiguous="NaT", nonexistent="NaT").dt.tz_convert("UTC")
    df.loc[~legacy, "created_at_ist"] = app_utc
    df["created_at_ist"] = df["created_at_ist"].dt.tz_convert("Asia/Kolkata")
    bad_timestamps = int(df["created_at_ist"].isna().sum())
    df = df[df["created_at_ist"].notna()].copy()
    audit.append({"step": "Timestamp parse", "rows": bad_timestamps, "action": "Dropped unparseable timestamps; UTC converted to IST and naive app times localized as IST"})

    # Duplicate copies can come from app + legacy POS. De-duplicate every raw order
    # record before separating delivered, refund and cancelled statuses.
    before_dedup = len(df)
    df = df.sort_values(["order_id", "source_system"]).drop_duplicates("order_id", keep="first")
    duplicate_count = before_dedup - len(df)
    audit.append({"step": "Duplicate raw order rows", "rows": duplicate_count, "action": "Kept one record per order_id across all statuses"})

    raw_test_count = int(df["is_test"].fillna(False).astype(bool).sum())
    audit.append({"step": "Test rows in raw data", "rows": raw_test_rows, "action": "Raw count before deduplication"})
    audit.append({"step": "Test rows after deduplication", "rows": raw_test_count, "action": "Test rows excluded from delivered analysis"})
    delivered_before_test = int(df["status"].eq("DELIVERED").sum())
    audit.append({"step": "Delivered rows before test removal", "rows": delivered_before_test, "action": "Delivered rows after deduplication"})
    # Refunds are negative rows with IDs suffixed -R. Keep them separate from delivered orders.
    refunds = df[df["status"].eq("REFUNDED")].copy()
    refunds["original_order_id"] = refunds["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
    cancelled_count = int(df["status"].eq("CANCELLED").sum())
    audit.append({"step": "Cancelled rows", "rows": cancelled_count, "action": "Excluded; only delivered orders are analyzed"})
    audit.append({"step": "Refund rows", "rows": len(refunds), "action": "Retained separately as negative GMV and linked to original order_id"})
    audit.append({"step": "Refunded GMV (absolute INR)", "rows": round(float(-refunds["gmv"].sum()), 2), "action": "Refund GMV amount; allocated to original order city and IST day/night band"})
    delivered = df[df["status"].eq("DELIVERED")].copy()

    test_count = int(delivered["is_test"].fillna(False).astype(bool).sum())
    delivered = delivered[~delivered["is_test"].fillna(False).astype(bool)].copy()
    audit.append({"step": "Test delivered orders removed", "rows": test_count, "action": "Removed test orders from delivered analysis"})

    # Keep only the canonical delivered orders for all core questions.
    delivered["hour"] = delivered["created_at_ist"].dt.hour
    delivered["is_night"] = delivered["hour"].between(0, 3)
    delivered["week_start"] = delivered["created_at_ist"].dt.floor("D") - pd.to_timedelta(delivered["created_at_ist"].dt.dayofweek, unit="D")
    delivered["on_time"] = delivered["delivered_minutes"].notna() & (delivered["delivered_minutes"] <= delivered["promised_minutes"])

    # Link negative refund rows to the original order so their time/city/night classification is inherited.
    refund_by_id = refunds.groupby("original_order_id", as_index=False)["gmv"].sum()
    refund_by_id = refund_by_id.rename(columns={"gmv": "refund_gmv"})
    delivered = delivered.merge(refund_by_id, left_on="order_id", right_on="original_order_id", how="left")
    delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0)
    delivered["refunded_gmv_positive"] = -delivered["refund_gmv"].clip(upper=0)

    # Store dimension is authoritative for night-enabled flag.
    store_cols = stores[["store_id", "night_enabled"]].drop_duplicates("store_id")
    delivered = delivered.merge(store_cols, on="store_id", how="left")
    delivered["night_enabled"] = delivered["night_enabled"].fillna(False).astype(bool)

    audit.append({"step": "Clean delivered orders", "rows": len(delivered), "action": "Delivered, non-test, unique order IDs"})
    quality = pd.DataFrame(audit)
    quality.attrs["raw_utc_rows"] = raw_utc_rows
    quality.attrs["raw_rows"] = len(raw_orders)
    quality.attrs["duplicate_rows_removed"] = duplicate_count
    quality.attrs["city_values_changed"] = city_fixed
    quality.attrs["test_orders_removed"] = test_count
    quality.attrs["bad_timestamps_removed"] = bad_timestamps
    return delivered, refunds, quality

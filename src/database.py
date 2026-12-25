import sqlite3
from pathlib import Path
import pandas as pd

def _sqlite_ready(df):
    out=df.copy()
    for col in out.columns:
        if pd.api.types.is_datetime64_any_dtype(out[col]):
            out[col]=out[col].astype(str)
        elif str(out[col].dtype).startswith("datetime64[ns,"):
            out[col]=out[col].astype(str)
    return out

def write_database(path, raw_orders, delivered, refunds, costed, store_nights, assignment, customers, stores, rider_costs):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as con:
        for name,frame in {
            "raw_orders":raw_orders,
            "cleaned_delivered_orders":delivered,
            "refund_rows":refunds,
            "post_launch_costed_orders":costed,
            "store_nights":store_nights,
            "experiment_assignment":assignment,
            "customers":customers,
            "stores":stores,
            "rider_costs":rider_costs,
        }.items():
            _sqlite_ready(frame).to_sql(name,con,index=False,if_exists="replace")
    return path

from pathlib import Path
import json
import pandas as pd

REQUIRED = {
    "orders.csv", "customers.csv", "stores.csv", "riders.csv",
    "experiment_assignment.csv", "cost_sheet.json", "cost_rider_by_hour.csv"
}

def load_dataset(data_dir):
    data_dir = Path(data_dir)
    missing = REQUIRED - {p.name for p in data_dir.iterdir() if p.is_file()}
    if missing:
        raise FileNotFoundError(f"Missing dataset files in {data_dir}: {sorted(missing)}")
    data = {
        "orders": pd.read_csv(data_dir / "orders.csv"),
        "customers": pd.read_csv(data_dir / "customers.csv"),
        "stores": pd.read_csv(data_dir / "stores.csv"),
        "riders": pd.read_csv(data_dir / "riders.csv"),
        "assignment": pd.read_csv(data_dir / "experiment_assignment.csv"),
        "costs": json.loads((data_dir / "cost_sheet.json").read_text(encoding="utf-8")),
        "rider_costs": pd.read_csv(data_dir / "cost_rider_by_hour.csv"),
    }
    return data

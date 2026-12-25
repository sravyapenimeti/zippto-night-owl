import pandas as pd
from src.data_cleaning import normalize_city, parse_created_at

def test_city_aliases():
    assert normalize_city("BLR") == "Bengaluru"
    assert normalize_city("bombay") == "Mumbai"
    assert normalize_city(" gurgaon ") == "Gurugram"

def test_utc_to_ist():
    row={"created_at":"2026-09-28T00:00:00Z","source_system":"legacy_pos"}
    ts=parse_created_at(row)
    assert str(ts) == "2026-09-28 05:30:00+05:30"

def test_naive_app_is_ist():
    row={"created_at":"2026-09-28 00:00:00","source_system":"app"}
    ts=parse_created_at(row)
    assert ts.hour == 0 and ts.tzinfo is not None

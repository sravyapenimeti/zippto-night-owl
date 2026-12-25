from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CLEAN_DIR = DATA_DIR / "cleaned"
REPORT_DIR = ROOT / "reports"
DB_PATH = DATA_DIR / "zippto.db"

LAUNCH_IST = "2026-09-28 00:00:00"
NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 4  # exclusive
CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]

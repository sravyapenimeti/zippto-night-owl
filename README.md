<<<<<<< HEAD
# Zippto Night Owl — Data Analyst (Gen AI) Build

End-to-end analytics project for evaluating whether midnight–4 AM grocery orders are profitable and whether free delivery changes customer behavior.

## Dataset setup

1. Download/extract the supplied `zippto_night_owl_v1.1.zip`.
2. Put these files directly in `data/raw/`:
   - `orders.csv`
   - `customers.csv`
   - `stores.csv`
   - `riders.csv`
   - `experiment_assignment.csv`
   - `cost_sheet.json`
   - `cost_rider_by_hour.csv`
3. Keep `questions.md` and `README.md` from the source dataset if desired.

## Run locally (Windows PowerShell)

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
streamlit run dashboard/app.py
```

If PowerShell blocks activation, run:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Outputs

`main.py` creates:
- `reports/answer_table.csv` — all 12 questions and the query/logic used
- `reports/data_quality_report.csv`
- `reports/net_gmv_by_city.csv`
- `reports/margin_summary.csv`
- `reports/city_hour_margin.csv`
- `reports/experiment_summary.csv`
- `reports/experiment_weekly.csv`
- `reports/experiment_effects.csv` — user-level effects, confidence intervals and p-values
- `reports/night_demand_forecast.csv` — 28-day post-launch forecast
- `reports/night_users_daytime_behavior.csv` — daytime order comparison for night users
- `reports/ai_judgment.md`
- `reports/cfo_memo.pdf`
- `data/cleaned/cleaned_delivered_orders.csv`
- `data/zippto.sqlite` — SQLite tables used by `sql/*.sql`

## Definitions and implementation notes

- Night is 00:00–03:59:59 IST; 04:00 belongs to day.
- `app` naive timestamps are interpreted as IST; `legacy_pos` timestamps with `Z` are UTC and converted to IST.
- City aliases are mapped to Bengaluru, Mumbai, Gurugram and Hyderabad.
- Only delivered, non-test orders are included in the main order table.
- Duplicate raw order records across statuses are removed by `order_id`, keeping one canonical row; only delivered, non-test rows enter the KPI analysis. The audit includes raw and post-dedup test counts, delivered rows before/after test removal, cancelled rows and separately retained refund rows.
- Refund rows are negative GMV rows with `-R` suffix; they are linked to their original order and allocated to the original order's city and night/day period.
- Net revenue = 22% × (GMV − discount − linked refunded GMV) + delivery fee. Refund rows are linked back to their original delivered orders before the margin calculation.
- Rider cost is assigned by IST hour; packaging is ₹7/order.
- Night store cost is ₹2,300 for every night-enabled store-night from launch to the last data date, including zero-order store-nights. The total is deducted from night contribution.
- Experiment conversion is not directly observable because the dataset has no sessions/impressions. `customers_with_order / assigned_users` is reported as an orderer-rate proxy. Frequency, AOV and fully loaded contribution are computed per assigned user / order as labeled.
- Experiment effects include Welch tests and bootstrap 95% confidence intervals. Randomisation balance is checked on city and signup month; weekly night orders per assigned user are used to inspect novelty.
- Night store fixed costs are allocated to experiment arms in proportion to each arm's night-order volume for the arm-level contribution comparison.
- Forecast is a 28-day daily night-order forecast using post-launch night orders only, with approximate 95% residual bands.
- The daytime-user bonus compares daytime order frequency for assigned users with at least one night order versus assigned users with no night order. This is descriptive, not causal.
- Ask the Data uses precomputed tables. For an optional LLM explanation layer, create a local `.env` file with `OPENAI_API_KEY=...` and `OPENAI_MODEL=...`. Do not commit `.env`. Without these settings, the dashboard uses a deterministic local fallback.
- `python main.py` creates `data/zippto.sqlite`; run the SQL scripts in `sql/` against that database.

## Mandatory AI judgment section (include in final submission)

AI was used to accelerate code scaffolding, query drafting, and interpretation. Every reported metric is computed from the supplied CSVs using deterministic Python/SQL logic. Validate the output by rerunning the pipeline, checking row counts and spot-checking joins/aggregations. One documented AI mistake: an early novelty analysis grouped by calendar date while calling the result weekly. This was corrected to ISO-week aggregation and checked against the eight-week launch window. Another important limitation: true conversion cannot be calculated without session/impression data, so orderer rate is clearly labeled as a proxy. See `reports/ai_judgment.md` for the full validation notes.

## GitHub

```powershell
git init
git add .
git commit -m "Build Zippto Night Owl analytics"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/zippto-night-owl.git
git push -u origin main
```

Make the repository public in GitHub repository Settings → General → Change repository visibility.
=======
# zippto-night-owl
>>>>>>> 2fce166f79a5c3cbfec69096b6b42f889dc0d805

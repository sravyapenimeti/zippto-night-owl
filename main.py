from pathlib import Path
import pandas as pd
from src.data_loader import load_dataset
from src.data_cleaning import clean_data
from src.unit_economics import attach_costs, margin_summary, city_hour_margin
from src.business_metrics import build_answer_table, night_user_day_behavior
from src.experiment_analysis import analyze_experiment
from src.forecasting import forecast_night_demand
from src.report_generator import create_cfo_memo
from src.database import write_database
from config import ROOT, RAW_DIR, CLEAN_DIR, REPORT_DIR

def main():
    data=load_dataset(RAW_DIR)
    delivered, refunds, quality=clean_data(data["orders"],data["stores"])
    costed, store_dates, fixed_cost=attach_costs(delivered,data["stores"],data["costs"],data["rider_costs"])
    answers, city_net=build_answer_table(delivered,costed,store_dates,quality.attrs["raw_utc_rows"],quality.attrs["duplicate_rows_removed"])
    margin=margin_summary(costed[costed["created_at_ist"]>=pd.Timestamp("2026-09-28",tz="Asia/Kolkata")],store_dates)
    city_margin=city_hour_margin(costed,store_dates)
    experiment=analyze_experiment(costed,data["assignment"],data["customers"],store_dates["fixed_cost"].sum())
    exp_summary=experiment["summary"].set_index("experiment_group")
    free_rate=float(exp_summary.loc["free_delivery","night_orders_per_assigned_user"])
    control_rate=float(exp_summary.loc["control","night_orders_per_assigned_user"])
    answers.loc[answers["question"].eq(12),"answer"] = (
        f"Free delivery: {free_rate:.4f}; Control: {control_rate:.4f}; Lift: {experiment['night_order_lift_pct']:.2f}%"
    )
    forecast=forecast_night_demand(delivered)
    day_behavior=night_user_day_behavior(delivered,data["assignment"])
    REPORT_DIR.mkdir(parents=True,exist_ok=True); CLEAN_DIR.mkdir(parents=True,exist_ok=True)
    delivered.to_csv(CLEAN_DIR/"cleaned_delivered_orders.csv",index=False)
    quality.to_csv(REPORT_DIR/"data_quality_report.csv",index=False)
    answers.to_csv(REPORT_DIR/"answer_table.csv",index=False)
    city_net.to_csv(REPORT_DIR/"net_gmv_by_city.csv",index=False)
    margin.to_csv(REPORT_DIR/"margin_summary.csv",index=False)
    city_margin.to_csv(REPORT_DIR/"city_hour_margin.csv",index=False)
    experiment["summary"].to_csv(REPORT_DIR/"experiment_summary.csv",index=False)
    experiment["effects"].to_csv(REPORT_DIR/"experiment_effects.csv",index=False)
    experiment["weekly"].to_csv(REPORT_DIR/"experiment_weekly.csv",index=False)
    forecast.to_csv(REPORT_DIR/"night_demand_forecast.csv",index=False)
    day_behavior.to_csv(REPORT_DIR/"night_users_daytime_behavior.csv",index=False)
    experiment["summary"].attrs["city_balance_p"] = experiment["city_balance_p"]
    experiment["summary"].attrs["signup_month_balance_p"] = experiment["signup_month_balance_p"]
    create_cfo_memo(REPORT_DIR/"cfo_memo.pdf",answers,margin,experiment["summary"],experiment["effects"],city_margin)
    write_database(ROOT/"data"/"zippto.sqlite",data["orders"],delivered,refunds,costed,store_dates,data["assignment"],data["customers"],data["stores"],data["rider_costs"])
    print("\n12 BUSINESS ANSWERS\n",answers.to_string(index=False))
    print("\nMARGIN SUMMARY\n",margin.to_string(index=False))
    print("\nEXPERIMENT\n",experiment["summary"].to_string(index=False))
    print("Night order lift (%):",experiment["night_order_lift_pct"])
    print("95% CI for difference:",experiment["night_order_diff_ci95"])
    print("Welch p-value:",experiment["night_order_welch_p"])
    print("\nCreated reports in",REPORT_DIR)

if __name__=="__main__":
    main()

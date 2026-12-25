import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

from config import RAW_DIR
from src.data_loader import load_dataset
from src.data_cleaning import clean_data
from src.unit_economics import attach_costs
from src.business_metrics import build_answer_table, night_user_day_behavior
from src.experiment_analysis import analyze_experiment
from src.forecasting import forecast_night_demand
from src.ai_analyst import answer_from_data

st.set_page_config(page_title="Zippto Night Owl",page_icon="🦉",layout="wide")
st.title("🦉 Zippto Night Owl — Night-time unit economics")
st.caption("Night = 00:00–04:00 IST | Launch = 28 September 2026")

@st.cache_data(show_spinner="Loading and cleaning source data...")
def get_data():
    x=load_dataset(RAW_DIR)
    delivered,refunds,quality=clean_data(x["orders"],x["stores"])
    costed,store_dates,fixed=attach_costs(delivered,x["stores"],x["costs"],x["rider_costs"])
    answers,city_net=build_answer_table(delivered,costed,store_dates,quality.attrs["raw_utc_rows"],quality.attrs["duplicate_rows_removed"])
    experiment=analyze_experiment(costed,x["assignment"],x["customers"],store_dates["fixed_cost"].sum())
    exp_summary=experiment["summary"].set_index("experiment_group")
    free_rate=float(exp_summary.loc["free_delivery","night_orders_per_assigned_user"])
    control_rate=float(exp_summary.loc["control","night_orders_per_assigned_user"])
    answers.loc[answers.question.eq(12),"answer"]=f"Free delivery: {free_rate:.4f}; Control: {control_rate:.4f}; Lift: {experiment['night_order_lift_pct']:.2f}%"
    forecast=forecast_night_demand(delivered)
    day_behavior=night_user_day_behavior(delivered,x["assignment"])
    return x,delivered,costed,quality,answers,city_net,experiment,forecast,store_dates,day_behavior

try:
    x,delivered,costed,quality,answers,city_net,experiment,forecast,store_dates,day_behavior=get_data()
except Exception as e:
    st.error(f"Could not load data: {e}")
    st.info("Extract the dataset files directly into data/raw/. Required: orders.csv, customers.csv, stores.csv, riders.csv, experiment_assignment.csv, cost_sheet.json and cost_rider_by_hour.csv.")
    st.stop()

launch=pd.Timestamp("2026-09-28",tz="Asia/Kolkata")
d_all=costed.merge(x["assignment"][["customer_id","experiment_group"]].drop_duplicates("customer_id"),on="customer_id",how="left")
d_all["hour_band"]=np.where(d_all["is_night"],"Night","Day")
d_all["week"]=d_all["created_at_ist"].dt.strftime("%G-W%V")

st.sidebar.header("Dashboard filters")
cities=sorted(d_all.city.dropna().unique())
city_filter=st.sidebar.multiselect("City",cities,default=cities)
band_filter=st.sidebar.multiselect("Hour band",["Night","Day"],default=["Night","Day"])
week_values=sorted(d_all.week.dropna().unique())
week_filter=st.sidebar.multiselect("Week",week_values,default=week_values)
groups=["free_delivery","control"]
group_filter=st.sidebar.multiselect("Experiment group",groups,default=groups)

scope=d_all[d_all.city.isin(city_filter)&d_all.hour_band.isin(band_filter)&d_all.week.isin(week_filter)].copy()
d=scope[scope.experiment_group.isin(group_filter)].copy()

# Calculate selected fixed store costs, including zero-order store-nights.
sd=store_dates.copy()
sd["week"]=pd.to_datetime(sd["service_date"]).dt.strftime("%G-W%V")
sd=sd[sd.city.isin(city_filter)&sd.week.isin(week_filter)]
fixed_scope=float(sd["fixed_cost"].sum()) if "Night" in band_filter else 0.0
if "Night" in band_filter and len(scope):
    all_night=float(scope.loc[scope.is_night,"order_id"].count())
    selected_night=float(d.loc[d.is_night,"order_id"].count())
    fixed_selected=fixed_scope*(selected_night/all_night) if all_night else 0.0
else:
    fixed_selected=0.0

orders_n=len(d)
gmv_sum=float(d.gmv.sum())
aov=float(d.gmv.mean()) if orders_n else np.nan
total_contribution=float(d.variable_contribution_before_store.sum()-fixed_selected)
cm_per_order=total_contribution/orders_n if orders_n else np.nan
on_time=float(d.on_time.mean()*100) if orders_n else np.nan
freq=d.groupby("customer_id").size()
repeat_rate=float((freq.ge(2).mean()*100)) if len(freq) else np.nan

st.caption(f"Filtered scope: {orders_n:,} delivered orders | {len(city_filter)} cities | {len(week_filter)} weeks | {', '.join(group_filter) if group_filter else 'no experiment groups'}")
k=st.columns(6)
k[0].metric("Delivered orders",f"{orders_n:,}")
k[1].metric("GMV",f"₹{gmv_sum:,.0f}")
k[2].metric("AOV",f"₹{aov:,.2f}" if orders_n else "—")
k[3].metric("Contribution / order",f"₹{cm_per_order:,.2f}" if orders_n else "—")
k[4].metric("Repeat rate",f"{repeat_rate:.1f}%" if len(freq) else "—")
k[5].metric("On-time",f"{on_time:.1f}%" if orders_n else "—")

left,right=st.columns(2)
with left:
    st.subheader("Delivered orders by IST hour")
    st.plotly_chart(px.histogram(d,x="hour",nbins=24,title="Order volume by hour"),use_container_width=True)
with right:
    st.subheader("GMV by city")
    g=d.groupby("city",as_index=False).gmv.sum()
    st.plotly_chart(px.bar(g,x="city",y="gmv"),use_container_width=True)

# Fully loaded city/hour margin for the currently selected filters.
rows=[]
for (city,band),f in d.groupby(["city","hour_band"]):
    if band=="Night":
        city_fixed=float(sd.loc[sd.city.eq(city),"fixed_cost"].sum())
        city_scope=scope[(scope.city.eq(city))&scope.is_night]
        city_selected=d[(d.city.eq(city))&d.is_night]
        denom=len(city_scope)
        fixed=city_fixed*(len(city_selected)/denom) if denom else 0.0
    else:
        fixed=0.0
    total=float(f.variable_contribution_before_store.sum()-fixed)
    rows.append({"city":city,"hour_band":band,"orders":len(f),"contribution_margin":total,
                 "contribution_margin_per_order":total/len(f) if len(f) else np.nan})
margin_view=pd.DataFrame(rows)
st.subheader("Contribution margin per order by city and hour band")
if not margin_view.empty:
    st.plotly_chart(px.bar(margin_view,x="city",y="contribution_margin_per_order",color="hour_band",barmode="group"),use_container_width=True)
    st.dataframe(margin_view,use_container_width=True,hide_index=True)

st.subheader("12 business questions — answer table")
st.dataframe(answers,use_container_width=True,hide_index=True)

st.subheader("Experiment readout")
st.dataframe(experiment["summary"],use_container_width=True,hide_index=True)
st.dataframe(experiment["effects"],use_container_width=True,hide_index=True)
st.write(f"Night orders per assigned user lift: **{experiment['night_order_lift_pct']:.2f}%**")
st.write(f"95% bootstrap CI for difference: {experiment['night_order_diff_ci95']}")
st.write(f"Welch test p-value: {experiment['night_order_welch_p']:.3g}")
st.write(f"Randomisation balance p-values — city: {experiment['city_balance_p']:.4f}; signup month: {experiment['signup_month_balance_p']:.4f}")
st.subheader("Weekly novelty check")
st.plotly_chart(px.line(experiment["weekly"],x="week",y="night_orders_per_assigned_user",color="experiment_group",markers=True),use_container_width=True)

st.subheader("Bonus: Do night users also order during the day?")
st.dataframe(day_behavior,use_container_width=True,hide_index=True)
if len(day_behavior)==2:
    night_day=float(day_behavior.loc[day_behavior.cohort.eq("Night users"),"day_orders_per_assigned_user"].iloc[0])
    no_night_day=float(day_behavior.loc[day_behavior.cohort.eq("No night order"),"day_orders_per_assigned_user"].iloc[0])
    st.write(f"Night users' daytime order frequency is {night_day:.3f} per assigned user vs {no_night_day:.3f} for users with no night order. This is descriptive, not causal.")

st.subheader("Four-week night demand forecast")
st.plotly_chart(px.line(forecast,x="date",y="forecast_orders",title="Forecasted night orders per day"),use_container_width=True)
st.dataframe(forecast,use_container_width=True,hide_index=True)

st.subheader("Data quality audit")
st.dataframe(quality,use_container_width=True,hide_index=True)

with st.expander("Order-level drill-down"):
    cols=["order_id","customer_id","city","created_at_ist","hour","hour_band","experiment_group","gmv","discount","refunded_gmv_positive","net_revenue","rider_cost","packaging_cost","variable_contribution_before_store","on_time"]
    st.dataframe(d[[c for c in cols if c in d.columns]].sort_values("created_at_ist",ascending=False),use_container_width=True,hide_index=True)

st.subheader("Ask the data")
question=st.text_input("Ask a question about the analysis",placeholder="Which city has the worst night margin?")
if st.button("Ask"):
    st.write(answer_from_data(question,{"city_margin":margin_view,"experiment":experiment["summary"],"answers":answers,"day_behavior":day_behavior}))
st.caption("Conversion limitation: no app-session or impression table was supplied. The experiment therefore reports assigned-user orderer rate as a conversion proxy, not true session-to-order conversion.")

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest, proportion_confint

def _bootstrap_diff(a, b, reps=400, seed=42):
    rng = np.random.default_rng(seed)
    a=np.asarray(a,dtype=float); b=np.asarray(b,dtype=float)
    if len(a)==0 or len(b)==0: return (np.nan,np.nan)
    vals=np.empty(reps)
    for i in range(reps):
        vals[i]=rng.choice(a,len(a),replace=True).mean()-rng.choice(b,len(b),replace=True).mean()
    return tuple(np.quantile(vals,[.025,.975]))

def analyze_experiment(orders, assignment, customers, fixed_store_cost=0.0):
    a=assignment[["customer_id","experiment_group"]].drop_duplicates("customer_id").copy()
    # Randomisation balance: compare city and signup cohort across assignment arms.
    a=a.merge(customers[["customer_id","city","signup_date"]],on="customer_id",how="left")
    d=orders[orders["created_at_ist"]>=pd.Timestamp("2026-09-28",tz="Asia/Kolkata")].copy()
    d=d.merge(a[["customer_id","experiment_group"]],on="customer_id",how="inner")
    per=a[["customer_id","experiment_group"]].copy()
    agg=d.groupby("customer_id").agg(
        total_orders=("order_id","size"),
        night_orders=("is_night","sum"),
        gmv=("gmv","sum"),
        net_revenue=("net_revenue","sum"),
        contribution=("variable_contribution_before_store","sum")
    ).reset_index()
    per=per.merge(agg,on="customer_id",how="left").fillna({"total_orders":0,"night_orders":0,"gmv":0,"net_revenue":0,"contribution":0})
    # Allocate fixed night store cost to experiment arms in proportion to their night-order volume.
    total_night_orders=float(per["night_orders"].sum())
    per["allocated_store_cost"]=np.where(
        total_night_orders>0,
        float(fixed_store_cost)*per["night_orders"]/total_night_orders,
        0.0
    )
    per["fully_loaded_contribution"]=per["contribution"]-per["allocated_store_cost"]
    per["aov_customer"]=np.where(per["total_orders"]>0,per["gmv"]/per["total_orders"],np.nan)

    rows=[]
    for group,g in per.groupby("experiment_group"):
        rows.append({"experiment_group":group,"assigned_users":len(g),
          "customers_with_order":int((g.total_orders>0).sum()),
          "orderer_rate_pct":100*(g.total_orders>0).mean(),
          "orders_per_assigned_user":g.total_orders.mean(),
          "night_orders_per_assigned_user":g.night_orders.mean(),
          "aov_per_orderer_inr":g.gmv.sum()/g.total_orders.sum() if g.total_orders.sum() else np.nan,
          "fully_loaded_margin_per_assigned_user":g.fully_loaded_contribution.mean(),
          "fully_loaded_margin_per_order":g.fully_loaded_contribution.sum()/g.total_orders.sum() if g.total_orders.sum() else np.nan})
    summary=pd.DataFrame(rows).set_index("experiment_group")
    groups={k:g for k,g in per.groupby("experiment_group")}
    free=groups.get("free_delivery",per.iloc[0:0]); control=groups.get("control",per.iloc[0:0])

    metric_rows=[]
    metrics=[
      ("Orderer rate (conversion proxy)", "ordered", lambda g:g["total_orders"].gt(0).astype(float)),
      ("Orders per assigned user", "frequency", lambda g:g["total_orders"].astype(float)),
      ("Night orders per assigned user", "night_frequency", lambda g:g["night_orders"].astype(float)),
      ("Mean customer-level AOV among orderers (INR)", "aov", lambda g:g["aov_customer"]),
      ("Fully loaded contribution per assigned user (INR)", "margin", lambda g:g["fully_loaded_contribution"].astype(float)),
    ]
    for label,key,fn in metrics:
        aa=fn(free).dropna().to_numpy(dtype=float)
        bb=fn(control).dropna().to_numpy(dtype=float)
        diff=float(aa.mean()-bb.mean()) if len(aa) and len(bb) else np.nan
        ci=_bootstrap_diff(aa,bb,reps=1000)
        test=stats.ttest_ind(aa,bb,equal_var=False,nan_policy="omit") if len(aa) and len(bb) else None
        lift=100*diff/bb.mean() if len(bb) and abs(bb.mean())>1e-12 else np.nan
        metric_rows.append({"metric":label,"free_delivery_mean":float(aa.mean()) if len(aa) else np.nan,
            "control_mean":float(bb.mean()) if len(bb) else np.nan,"difference_free_minus_control":diff,
            "relative_lift_pct":lift,"difference_ci95_low":float(ci[0]),"difference_ci95_high":float(ci[1]),
            "welch_p_value":float(test.pvalue) if test else np.nan})
    effects=pd.DataFrame(metric_rows)
    # The main requested night-order lift is the user-level difference for night orders.
    night_row=effects[effects.metric.eq("Night orders per assigned user")].iloc[0]
    diff=float(night_row["difference_free_minus_control"])
    lift=float(night_row["relative_lift_pct"])
    ci=(float(night_row["difference_ci95_low"]),float(night_row["difference_ci95_high"]))
    p_night=float(night_row["welch_p_value"])

    # Randomization balance checks using city distribution chi-square.
    city_tab=pd.crosstab(a["city"],a["experiment_group"])
    chi2,p_city,_,_=stats.chi2_contingency(city_tab) if city_tab.shape[0]>1 and city_tab.shape[1]>1 else (np.nan,np.nan,None,None)
    signup=a.copy()
    signup["signup_month"]=pd.to_datetime(signup["signup_date"],errors="coerce").dt.to_period("M").astype(str)
    signup_tab=pd.crosstab(signup["signup_month"],signup["experiment_group"])
    chi2s,p_signup,_,_=stats.chi2_contingency(signup_tab) if signup_tab.shape[0]>1 and signup_tab.shape[1]>1 else (np.nan,np.nan,None,None)

    # Weekly novelty check: aggregate night orders into ISO weeks, retaining zero-order
    # assigned users in each arm's denominator.
    d_week=d.copy()
    d_week["week"]=d_week["created_at_ist"].dt.strftime("%G-W%V")
    weeks=sorted(d_week["week"].unique())
    wkrows=[]
    for week in weeks:
        active=d_week[d_week["week"].eq(week) & d_week["is_night"]]
        counts=active.groupby(["customer_id","experiment_group"]).size()
        for grp in ["free_delivery","control"]:
            ids=a.loc[a.experiment_group.eq(grp),"customer_id"]
            idx=pd.MultiIndex.from_arrays([ids,[grp]*len(ids)],names=["customer_id","experiment_group"])
            vals=counts.reindex(idx,fill_value=0).to_numpy()
            wkrows.append({"week":week,"experiment_group":grp,
                           "night_orders_per_assigned_user":vals.mean() if len(vals) else np.nan})
    weekly_summary=pd.DataFrame(wkrows)

    return {"customer_level":per,"summary":summary.reset_index(),"night_order_diff":diff,
            "night_order_lift_pct":lift,"night_order_diff_ci95":ci,
            "night_order_welch_p":p_night, "effects":effects,
            "city_balance_p":float(p_city),"signup_month_balance_p":float(p_signup),
            "weekly":weekly_summary}

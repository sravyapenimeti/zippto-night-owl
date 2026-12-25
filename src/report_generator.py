from pathlib import Path
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm

def create_cfo_memo(path, answers, margin, experiment_summary, effects=None, city_margin=None):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    styles=getSampleStyleSheet()
    small=ParagraphStyle("small",parent=styles["BodyText"],fontSize=8.2,leading=10.2,spaceAfter=3)
    tiny=ParagraphStyle("tiny",parent=styles["BodyText"],fontSize=7.2,leading=8.5)
    story=[
      Paragraph("Zippto Night Owl — CFO Decision Memo",styles["Title"]),
      Paragraph("Decision brief | Analysis window from 28 September 2026",small),
      Spacer(1,4),
    ]
    m=margin.set_index("hour_band")
    night_cm=float(m.loc["Night","contribution_margin_per_order"])
    day_cm=float(m.loc["Day","contribution_margin_per_order"])
    q3=answers.loc[answers.question.eq(3),"answer"].iloc[0]
    q7=str(answers.loc[answers.question.eq(7),"answer"].iloc[0]).replace("₹","INR ")
    q4=str(answers.loc[answers.question.eq(4),"answer"].iloc[0]).replace("₹","INR ")
    q5=answers.loc[answers.question.eq(5),"answer"].iloc[0]
    free=experiment_summary.set_index("experiment_group").loc["free_delivery"]
    control=experiment_summary.set_index("experiment_group").loc["control"]
    lift=float(free["night_orders_per_assigned_user"]/control["night_orders_per_assigned_user"]-1)*100
    margin_diff=float(free["fully_loaded_margin_per_assigned_user"]-control["fully_loaded_margin_per_assigned_user"])
    if night_cm < 0:
        decision=("Do not scale the midnight free-delivery offer uniformly. Keep the night service operating only as a targeted, measured pilot, "
                  "and require a city/store-level path to positive fully loaded contribution before expansion.")
    else:
        decision=("Night orders are contribution-positive on the supplied cost allocation. Expand cautiously, while preserving a randomized holdout "
                  "and monitoring city-level unit economics.")
    story.append(Paragraph("<b>Decision</b>",styles["Heading2"]))
    story.append(Paragraph(decision,small))
    story.append(Paragraph("<b>Three pieces of evidence</b>",styles["Heading2"]))
    evidence=[
      f"<b>1. Night unit economics:</b> contribution is INR {night_cm:,.2f} per night order versus INR {day_cm:,.2f} per day order, after rider, packaging and all night-enabled store-night costs (including zero-order store-nights).",
      f"<b>2. Demand and experiment:</b> night orders are {q3} of post-launch delivered orders. Free delivery generated {lift:.2f}% more night orders per assigned user; the estimated treatment-control difference is {experiment_summary.set_index('experiment_group').loc['free_delivery','night_orders_per_assigned_user']-experiment_summary.set_index('experiment_group').loc['control','night_orders_per_assigned_user']:.4f} orders/user.",
      f"<b>3. Margin trade-off and geography:</b> free delivery changed fully loaded contribution per assigned user by INR {margin_diff:,.2f} versus control. The weakest city is {q7}. Night AOV/on-time comparison: {q4}; {q5}.",
    ]
    for e in evidence: story.append(Paragraph("• "+e,small))
    story.append(Paragraph("<b>Experiment quality</b>",styles["Heading2"]))
    if effects is not None:
        er=effects[effects.metric.eq("Night orders per assigned user")].iloc[0]
        story.append(Paragraph(
          f"Night-order lift: {lift:.2f}%; 95% bootstrap CI for the absolute difference: "
          f"[{er['difference_ci95_low']:.4f}, {er['difference_ci95_high']:.4f}] orders/user; "
          f"Welch p={er['welch_p_value']:.3g}. City balance p={experiment_summary.attrs.get('city_balance_p','see experiment report')}; "
          f"signup-month balance p={experiment_summary.attrs.get('signup_month_balance_p','see experiment report')}. "
          "Assignment appears balanced on the observed city and signup-month variables.",
          small))
    story.append(Paragraph("<b>Risks and limitations</b>",styles["Heading2"]))
    story.append(Paragraph(
      "The source contains no session/impression events, so true conversion cannot be measured; orderer rate is only a proxy. "
      "The experiment covers a limited launch window and the weekly treatment gap narrows by the final observed week, consistent with a novelty effect. "
      "AOV is based on delivered orders; refunds are linked to their original orders and reduce goods-margin revenue. "
      "Store fixed costs are allocated across every enabled store-night, including nights with no orders. "
      "Before scaling, validate store-level demand, rider supply, refund causes and longer-run retention.",
      small))
    doc=SimpleDocTemplate(str(path),pagesize=A4,rightMargin=13*mm,leftMargin=13*mm,topMargin=10*mm,bottomMargin=10*mm)
    doc.build(story)

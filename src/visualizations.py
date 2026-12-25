import plotly.express as px
import plotly.graph_objects as go

def trend_chart(df, x, y, color=None, title=""):
    return px.line(df,x=x,y=y,color=color,markers=True,title=title)

def bar_chart(df,x,y,color=None,title=""):
    return px.bar(df,x=x,y=y,color=color,barmode="group",title=title)

def margin_chart(df):
    return px.bar(df,x="city",y="contribution_margin_per_order",color="hour_band",barmode="group",
                  title="Contribution margin per order by city and hour band")

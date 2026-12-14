import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Sales and profit dashboard", page_icon="📊", layout="wide")


@st.cache_data
def load_data():
    # Builds the synthetic dataset in code, so no CSV file is needed
    r=np.random.default_rng(42)
    products={"Electronics":[("Laptop",800,.72),("Smartphone",500,.68),("Headphones",80,.55)],
    "Furniture":[("Office Chair",150,.60),("Desk",250,.63)],
    "Clothing":[("Jacket",70,.48),("Sneakers",90,.52)],
    "Grocery":[("Coffee Pack",15,.70),("Snack Box",20,.72)]}
    items=[(c,*p) for c,l in products.items() for p in l]
    regions={"North":["Islamabad","Peshawar"],"Central":["Lahore","Faisalabad"],"South":["Karachi","Hyderabad"],"West":["Quetta"]}
    rows=[]
    for i,d in enumerate(sorted(r.choice(pd.date_range("2024-01-01","2025-12-31"),3000))):
        d=pd.Timestamp(d); c,name,price,cost=items[r.integers(len(items))]
        reg=str(r.choice(list(regions))); city=str(r.choice(regions[reg]))
        season=1.4 if d.month in (11,12) else 1
        units=max(1,int(r.poisson((6 if price<100 else 3)*season*(1.15 if d.year==2025 else 1))))
        price_u=round(price*r.uniform(.95,1.08),2)
        disc=float(r.choice([0,.05,.10,.15,.20],p=[.45,.2,.2,.1,.05]))
        gross=round(units*price_u,2); rev=round(gross*(1-disc),2)
        cogs=round(units*price*cost,2); gp=round(rev-cogs,2)
        opex=round(rev*r.uniform(.08,.18),2); np_=round(gp-opex,2)
        rows.append([f"ORD-{i+1:05d}",d.date(),reg,city,c,name,str(r.choice(["Online","Retail Store","Wholesale"],p=[.45,.4,.15])),
          str(r.choice(["Consumer","Corporate","Small Business"],p=[.55,.25,.2])),units,price_u,disc,gross,rev,cogs,gp,opex,np_,round(gp/rev*100,2),round(np_/rev*100,2)])
    cols="Order_ID,Date,Region,City,Category,Product,Sales_Channel,Customer_Segment,Units_Sold,Unit_Price,Discount_Rate,Gross_Sales,Revenue,COGS,Gross_Profit,Operating_Expenses,Net_Profit,Gross_Margin_Pct,Net_Margin_Pct".split(",")
    df=pd.DataFrame(rows,columns=cols)
    df["Date"] = pd.to_datetime(df["Date"])
    return df


df = load_data()

# Sidebar filters
st.sidebar.header("Filters")
first, last = df["Date"].min().date(), df["Date"].max().date()
dates = st.sidebar.date_input("Date range", (first, last), min_value=first, max_value=last)
if len(dates) != 2:
    st.info("Pick an end date to continue.")
    st.stop()
start, end = pd.Timestamp(dates[0]), pd.Timestamp(dates[1])

mask = pd.Series(True, index=df.index)
for column, label in [
    ("Region", "Region"),
    ("Category", "Category"),
    ("Sales_Channel", "Sales channel"),
    ("Customer_Segment", "Customer segment"),
]:
    chosen = st.sidebar.multiselect(label, sorted(df[column].unique()), placeholder="All")
    if chosen:
        mask &= df[column].isin(chosen)

data = df[mask & df["Date"].between(start, end)]
year = pd.DateOffset(years=1)
previous = df[mask & df["Date"].between(start - year, end - year)]
# Compare only when a full earlier period exists and does not overlap this one
can_compare = start - year >= df["Date"].min() and end - year < start

st.title("Sales and profit dashboard")
st.caption("Synthetic sample data created for a student project.")

if data.empty:
    st.warning("No orders match these filters. Widen the date range or clear a filter.")
    st.stop()


def totals(frame):
    revenue = frame["Revenue"].sum()
    profit = frame["Net_Profit"].sum()
    margin = profit / revenue * 100 if revenue else 0
    return revenue, profit, margin, frame["Units_Sold"].sum()


now, before = totals(data), totals(previous)
labels = ["Revenue", "Net profit", "Net margin", "Units sold"]
formats = ["{:,.0f}", "{:,.0f}", "{:.1f}%", "{:,.0f}"]
for i, box in enumerate(st.columns(4)):
    delta = None
    if can_compare and before[i]:
        if i == 2:
            delta = f"{now[i] - before[i]:+.1f} points"
        else:
            delta = f"{(now[i] - before[i]) / abs(before[i]) * 100:+.1f}%"
    box.metric(labels[i], formats[i].format(now[i]), delta)
if can_compare:
    st.caption("Changes compare with the same dates one year earlier.")

overview, breakdown, losses, table = st.tabs(["Trend", "Breakdown", "Loss makers", "Data"])

with overview:
    monthly = data.resample("MS", on="Date")[["Revenue", "Gross_Profit", "Net_Profit"]].sum()
    st.plotly_chart(px.line(monthly, markers=True, title="Monthly performance"))

with breakdown:
    left, right = st.columns(2)
    products = data.groupby("Product")["Net_Profit"].sum().sort_values()
    left.plotly_chart(px.bar(products, orientation="h", title="Net profit by product"))
    regions = data.groupby("Region")[["Revenue", "Net_Profit"]].sum()
    right.plotly_chart(px.bar(regions, barmode="group", title="Revenue and profit by region"))

with losses:
    lost = data[data["Net_Profit"] < 0]
    st.write(f"{len(lost):,} of {len(data):,} orders lost money, "
             f"a combined {-lost['Net_Profit'].sum():,.0f}.")
    rate = data.assign(Lost=data["Net_Profit"] < 0).groupby("Discount_Rate")["Lost"].mean() * 100
    rate.index = [f"{d:.0%}" for d in rate.index]
    st.plotly_chart(px.bar(rate, title="Share of orders losing money at each discount",
                           labels={"index": "Discount", "value": "Orders losing money (%)"})
                    .update_layout(showlegend=False))
    st.dataframe(lost.sort_values("Net_Profit"), hide_index=True)

with table:
    st.dataframe(data, hide_index=True)
    st.download_button("Download filtered data", data.to_csv(index=False),
                       "filtered_sales.csv", "text/csv")

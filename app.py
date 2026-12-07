from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

st.set_page_config(
    page_title="Superstore Executive BI Dashboard",
    page_icon="📊",
    layout="wide",
)


@st.cache_data
def load_data() -> pd.DataFrame:
    data_path = Path(__file__).parent / "data" / "Sample - Superstore.csv"
    df = pd.read_csv(data_path, encoding="latin1")

    for col in ["Order Date", "Ship Date"]:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce")

    df = df.dropna(subset=["Order Date"]).copy()
    df["YearMonth"] = df["Order Date"].dt.to_period("M").astype(str)
    df["Profit_Margin_Pct"] = np.where(
        df["Sales"] != 0, (df["Profit"] / df["Sales"]) * 100.0, 0.0
    )
    return df


try:
    df = load_data()
except FileNotFoundError:
    st.error("Missing file: data/Sample - Superstore.csv")
    st.stop()
except Exception as exc:
    st.error(f"Error loading data: {exc}")
    st.stop()

st.sidebar.header("OLAP Filters")

regions = sorted(df["Region"].dropna().unique().tolist())
categories = sorted(df["Category"].dropna().unique().tolist())
segments = sorted(df["Segment"].dropna().unique().tolist())

selected_regions = st.sidebar.multiselect("Region", regions, default=regions)
selected_categories = st.sidebar.multiselect("Category", categories, default=categories)
selected_segments = st.sidebar.multiselect("Segment", segments, default=segments)

min_date = df["Order Date"].min().date()
max_date = df["Order Date"].max().date()
date_range = st.sidebar.date_input(
    "Order Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

filtered = df[
    df["Region"].isin(selected_regions)
    & df["Category"].isin(selected_categories)
    & df["Segment"].isin(selected_segments)
].copy()

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_d = pd.to_datetime(date_range[0])
    end_d = pd.to_datetime(date_range[1]) + pd.Timedelta(days=1) - pd.Timedelta(microseconds=1)
    filtered = filtered[
        (filtered["Order Date"] >= start_d) & (filtered["Order Date"] <= end_d)
    ]

if filtered.empty:
    st.warning("No records match the selected filters.")
    st.stop()

st.title("Superstore Executive BI Dashboard")
st.caption("Interactive Sales, Profit, and Margin BI Dashboard")

total_sales = float(filtered["Sales"].sum())
total_profit = float(filtered["Profit"].sum())
avg_margin = (total_profit / total_sales * 100.0) if total_sales != 0 else 0.0
total_orders = int(filtered["Order ID"].nunique())
avg_discount = float(filtered["Discount"].mean() * 100.0)

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Sales", f"${total_sales:,.0f}")
k2.metric("Total Profit", f"${total_profit:,.0f}")
k3.metric(
    "Profit Margin",
    f"{avg_margin:.1f}%",
    delta=f"{avg_margin - 12.0:+.1f} pts vs 12% target",
)
k4.metric("Unique Orders", f"{total_orders:,}")
k5.metric("Avg Discount", f"{avg_discount:.1f}%")

st.divider()

cat_summary = filtered.groupby("Category", as_index=False).agg(
    Sales=("Sales", "sum"),
    Profit=("Profit", "sum"),
)
cat_summary["Margin_Pct"] = np.where(
    cat_summary["Sales"] != 0,
    cat_summary["Profit"] / cat_summary["Sales"] * 100.0,
    0.0,
)

if not cat_summary.empty:
    top_sales_cat = cat_summary.sort_values("Sales", ascending=False).iloc[0]
    lowest_margin_cat = cat_summary.sort_values("Margin_Pct", ascending=True).iloc[0]

    if lowest_margin_cat["Margin_Pct"] < 5.0:
        st.warning(
            f"Top Sales Category: {top_sales_cat['Category']} (${top_sales_cat['Sales']:,.0f}) | "
            f"Lowest Margin Category: {lowest_margin_cat['Category']} ({lowest_margin_cat['Margin_Pct']:.1f}%)"
        )
    else:
        st.success(
            f"Top Sales Category: {top_sales_cat['Category']} (${top_sales_cat['Sales']:,.0f}) | "
            f"Lowest Margin Category: {lowest_margin_cat['Category']} ({lowest_margin_cat['Margin_Pct']:.1f}%)"
        )

st.subheader("Monthly Sales & Profit Margin (%)")
monthly = (
    filtered.groupby("YearMonth", as_index=False)
    .agg(Sales=("Sales", "sum"), Profit=("Profit", "sum"))
    .sort_values("YearMonth")
)
monthly["Margin_Pct"] = np.where(
    monthly["Sales"] != 0,
    monthly["Profit"] / monthly["Sales"] * 100.0,
    0.0,
)

fig_trend = make_subplots(specs=[[{"secondary_y": True}]])
fig_trend.add_trace(
    go.Bar(
        x=monthly["YearMonth"],
        y=monthly["Sales"],
        name="Sales ($)",
        marker_color="#3B82F6",
    ),
    secondary_y=False,
)
fig_trend.add_trace(
    go.Scatter(
        x=monthly["YearMonth"],
        y=monthly["Margin_Pct"],
        name="Profit Margin (%)",
        mode="lines+markers",
        line=dict(color="#10B981", width=2.5),
    ),
    secondary_y=True,
)
fig_trend.update_layout(hovermode="x unified", template="plotly_dark", height=380)
fig_trend.update_yaxes(title_text="Sales ($)", secondary_y=False)
fig_trend.update_yaxes(title_text="Profit Margin (%)", secondary_y=True)
st.plotly_chart(fig_trend, use_container_width=True)

c1, c2 = st.columns(2)

with c1:
    st.subheader("Sales by Category (Colored by Margin %)")
    cat_sorted = cat_summary.sort_values("Sales", ascending=True)
    fig_bar = px.bar(
        cat_sorted,
        x="Sales",
        y="Category",
        orientation="h",
        color="Margin_Pct",
        color_continuous_scale="Tealgrn",
        text_auto="$.2s",
        template="plotly_dark",
        labels={"Sales": "Total Sales ($)", "Margin_Pct": "Margin (%)"},
    )
    fig_bar.update_layout(height=360)
    st.plotly_chart(fig_bar, use_container_width=True)

with c2:
    st.subheader("Sales vs. Profit by Category")
    fig_scatter = px.scatter(
        filtered,
        x="Sales",
        y="Profit",
        color="Category",
        hover_data=["Sub-Category", "Region", "Segment", "Discount"],
        template="plotly_dark",
    )
    fig_scatter.update_layout(height=360)
    st.plotly_chart(fig_scatter, use_container_width=True)

st.subheader("Filtered Data Preview & CSV Export")
display_cols = [
    col
    for col in [
        "Order ID",
        "Order Date",
        "Region",
        "Segment",
        "Category",
        "Sub-Category",
        "Sales",
        "Profit",
        "Discount",
    ]
    if col in filtered.columns
]
st.dataframe(filtered[display_cols].head(200), use_container_width=True, hide_index=True)

csv_bytes = filtered.to_csv(index=False).encode("utf-8")
st.download_button(
    label="Download Filtered CSV",
    data=csv_bytes,
    file_name="filtered_superstore_data.csv",
    mime="text/csv",
)

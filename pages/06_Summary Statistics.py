import altair as alt
import pandas as pd
import streamlit as st

from app.utils import (check_password, get_file_from_s3, get_summary_stats,
                       mapUpdateKnownSharks)

if not check_password():
    st.stop()  # Do not continue if check_password is not True.ga 


st.set_page_config(layout="wide")

st.title("Summary Statistics")

mapping_file = get_file_from_s3(
    bucket_name="mada-whales-python",
    object_key="files/mapping_testset.parquet",
)

shark_sightings = get_file_from_s3(
    bucket_name="mada-whales-python", object_key="sharks/sightings.parquet"
)

known_sharks = mapUpdateKnownSharks(shark_sightings, mapping_file)
total_trips = shark_sightings["trip_id"].dropna().nunique()

all_time_stats = get_summary_stats(known_sharks.copy(), frequency="All Time").reset_index()
all_time_row = all_time_stats.iloc[0]

st.subheader("All Time")
st.caption("A quick snapshot of the full identified shark dataset.")

metric_1, metric_2, metric_3, metric_4, metric_5 = st.columns(5)
metric_1.metric("Total trips", f"{int(total_trips):,}")
metric_2.metric("Total sightings", f"{int(all_time_row['Total sightings']):,}")
metric_3.metric("Unique sharks", f"{int(all_time_row['Unique sightings']):,}")
metric_4.metric("Sightings per shark", f"{all_time_row['Sightings per shark']:.2f}")
metric_5.metric("Average size", f"{all_time_row['Average size']:.2f} m")

detail_1, detail_2 = st.columns(2)
detail_1.metric("Male % of total", f"{all_time_row['Male % of total']:.1f}%")
detail_2.metric(
    "Female % of total",
    f"{100 - all_time_row['Male % of total']:.1f}%"
)

st.subheader("Trends")
trend_frequency = st.radio(
    "View trend table by",
    ["Yearly", "Weekly"],
    horizontal=True,
)

trend_stats = get_summary_stats(known_sharks.copy(), frequency=trend_frequency).reset_index()
trend_stats = trend_stats.rename(columns={"Unique sightings": "Unique sharks"})

trip_periods = shark_sightings.copy()
trip_periods["survey_start"] = pd.to_datetime(
    trip_periods["survey_start"], errors="coerce", utc=True
)
trip_periods = trip_periods.dropna(subset=["survey_start"])

if trend_frequency == "Yearly":
    trip_periods["Period"] = trip_periods["survey_start"].dt.to_period("Y")
else:
    trip_periods["Period"] = trip_periods["survey_start"].dt.to_period("W")

trip_counts = (
    trip_periods.groupby("Period")["trip_id"]
    .nunique()
    .reset_index(name="Trips")
)

trend_stats = trip_counts.merge(trend_stats, on="Period", how="right")

# Date used by the charts
trend_stats["Chart date"] = trend_stats["Period"].dt.start_time

# Clean existing metrics
trend_stats["Trips"] = trend_stats["Trips"].fillna(0).astype(int)

if "Male % of total" in trend_stats.columns:
    trend_stats["Male % of total"] = trend_stats["Male % of total"].round(1)

if "Sightings per shark" in trend_stats.columns:
    trend_stats["Sightings per shark"] = trend_stats["Sightings per shark"].round(2)

if "Average size" in trend_stats.columns:
    trend_stats["Average size"] = trend_stats["Average size"].round(2)


# Additional trend metrics
trend_stats["Sharks per trip"] = (
    trend_stats["Total sightings"] / trend_stats["Trips"]
)

trend_stats["New sharks %"] = (
    100 * trend_stats["Unique sharks"] / trend_stats["Total sightings"]
)

# Remove divide-by-zero values
trend_stats["Sharks per trip"] = (
    trend_stats["Sharks per trip"]
    .replace([float("inf"), float("-inf")], pd.NA)
    .round(2)
)

trend_stats["New sharks %"] = (
    trend_stats["New sharks %"]
    .replace([float("inf"), float("-inf")], pd.NA)
    .round(1)
)


# IMPORTANT: create chart_data only AFTER all metrics exist
chart_data = trend_stats.copy()

if trend_frequency == "Yearly":
    chart_data["Chart label"] = chart_data["Chart date"].dt.strftime("%Y")
else:
    chart_data["Chart label"] = chart_data["Chart date"].dt.strftime("%Y-%m-%d")


# Convert Period to text for display/tooltips
chart_data["Period"] = chart_data["Period"].astype(str)
trend_stats["Period"] = trend_stats["Period"].astype(str)


# Columns displayed in the table
trend_stats = trend_stats[
    [
        "Period",
        "Trips",
        "Total sightings",
        "Unique sharks",
        "Sharks per trip",
        "New sharks %",
        "Sightings per shark",
        "Average size",
        "Male % of total",
    ]
]

chart_cols = st.columns(3)

def make_line_chart(data, value_column, title, tooltip_format=",.2f"):
    return (
        alt.Chart(data)
        .mark_line(
            point=True,
            strokeWidth=3,
            color="#2A6F97",
        )
        .encode(
            x=alt.X(
                "Chart date:T",
                title=None,
                axis=alt.Axis(
                    format="%Y" if trend_frequency == "Yearly" else "%b %Y",
                    labelAngle=0,
                ),
            ),
            y=alt.Y(
                f"{value_column}:Q",
                title=title,
                scale=alt.Scale(zero=False),
            ),
            tooltip=[
                alt.Tooltip("Period:N", title="Period"),
                alt.Tooltip(
                    f"{value_column}:Q",
                    title=title,
                    format=tooltip_format,
                ),
            ],
        )
        .properties(height=280)
        .interactive()
        .configure_view(strokeOpacity=0)
        .configure_axis(gridColor="#4A5568")
    )

def make_bar_chart(data, value_column, title):
    return (
        alt.Chart(data)
        .mark_bar(
            color="#2A6F97",
            cornerRadiusTopLeft=3,
            cornerRadiusTopRight=3,
        )
        .encode(
            x=alt.X(
                "Chart label:N",
                title=None,
                sort=None,
                axis=alt.Axis(
                    labelAngle=0,
                    labelOverlap=True,
                ),
            ),
            y=alt.Y(
                f"{value_column}:Q",
                title=title,
            ),
            tooltip=[
                alt.Tooltip("Period:N", title="Period"),
                alt.Tooltip(
                    f"{value_column}:Q",
                    title=title,
                    format=",.2f",
                ),
            ],
        )
        .properties(height=280)
        .configure_view(strokeOpacity=0)
    )


chart_cols[0].subheader("Trips")
chart_cols[0].altair_chart(
    make_bar_chart(chart_data, "Trips", "Trips"),
    use_container_width=True,
)

chart_cols[1].subheader("Total Sightings")
chart_cols[1].altair_chart(
    make_bar_chart(chart_data, "Total sightings", "Total sightings"),
    use_container_width=True,
)

chart_cols[2].subheader("New Sharks Seen")
chart_cols[2].altair_chart(
    make_bar_chart(chart_data, "Unique sharks", "New sharks seen"),
    use_container_width=True,
)

line_chart_cols = st.columns(3)

line_chart_cols[0].subheader("Sharks Seen per Trip")
line_chart_cols[0].altair_chart(
    make_line_chart(
        chart_data,
        "Sharks per trip",
        "Sharks per trip",
    ),
    use_container_width=True,
)

line_chart_cols[1].subheader("% of Sightings that are New Sharks")
line_chart_cols[1].altair_chart(
    make_line_chart(
        chart_data,
        "New sharks %",
        "% of sightings that are new sharks",
        ".1f",
    ),
    use_container_width=True,
)

line_chart_cols[2].subheader("Average Size")
line_chart_cols[2].altair_chart(
    make_line_chart(
        chart_data,
        "Average size",
        "Average size (m)",
    ),
    use_container_width=True,
)

st.dataframe(trend_stats, hide_index=True, use_container_width=True)

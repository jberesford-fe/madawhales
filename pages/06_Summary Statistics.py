import altair as alt
import pandas as pd
import streamlit as st

from app.utils import (
    check_password,
    get_file_from_s3,
    get_summary_stats,
    mapUpdateKnownSharks,
)


if not check_password():
    st.stop()


st.set_page_config(layout="wide")

st.title("Summary Statistics")


# ---------------------------------------------------------
# Load data
# ---------------------------------------------------------

mapping_file = get_file_from_s3(
    bucket_name="mada-whales-python",
    object_key="files/mapping_testset.parquet",
)

shark_sightings = get_file_from_s3(
    bucket_name="mada-whales-python",
    object_key="sharks/sightings.parquet",
)

known_sharks = mapUpdateKnownSharks(
    shark_sightings,
    mapping_file,
)

total_trips = (
    shark_sightings["trip_id"]
    .dropna()
    .nunique()
)


# ---------------------------------------------------------
# All-time statistics
# ---------------------------------------------------------

all_time_stats = (
    get_summary_stats(
        known_sharks.copy(),
        frequency="All Time",
    )
    .reset_index()
)

all_time_row = all_time_stats.iloc[0]


st.subheader("All Time")

st.caption(
    "A quick snapshot of the full identified shark dataset."
)


metric_1, metric_2, metric_3, metric_4, metric_5 = st.columns(5)

metric_1.metric(
    "Total trips",
    f"{int(total_trips):,}",
)

metric_2.metric(
    "Total sightings",
    f"{int(all_time_row['Total sightings']):,}",
)

metric_3.metric(
    "Unique sharks",
    f"{int(all_time_row['Unique sightings']):,}",
)

metric_4.metric(
    "Sightings per shark",
    f"{all_time_row['Sightings per shark']:.2f}",
)

metric_5.metric(
    "Average size",
    f"{all_time_row['Average size']:.2f} m",
)


detail_1, detail_2 = st.columns(2)

detail_1.metric(
    "Male % of total",
    f"{all_time_row['Male % of total']:.1f}%",
)

detail_2.metric(
    "Female % of total",
    f"{100 - all_time_row['Male % of total']:.1f}%",
)


# ---------------------------------------------------------
# Trends
# ---------------------------------------------------------

st.subheader("Trends")

trend_frequency = st.radio(
    "View trend table by",
    ["Yearly", "Weekly"],
    horizontal=True,
)


trend_stats = (
    get_summary_stats(
        known_sharks.copy(),
        frequency=trend_frequency,
    )
    .reset_index()
)

trend_stats = trend_stats.rename(
    columns={
        "Unique sightings": "Unique sharks"
    }
)


# ---------------------------------------------------------
# Trip counts by period
# ---------------------------------------------------------

trip_periods = shark_sightings.copy()

trip_periods["survey_start"] = pd.to_datetime(
    trip_periods["survey_start"],
    errors="coerce",
    utc=True,
)

trip_periods = trip_periods.dropna(
    subset=["survey_start"]
)


if trend_frequency == "Yearly":

    trip_periods["Period"] = (
        trip_periods["survey_start"]
        .dt.to_period("Y")
    )

else:

    trip_periods["Period"] = (
        trip_periods["survey_start"]
        .dt.to_period("W")
    )


trip_counts = (
    trip_periods
    .groupby("Period")["trip_id"]
    .nunique()
    .reset_index(name="Trips")
)


trend_stats = trip_counts.merge(
    trend_stats,
    on="Period",
    how="right",
)


# ---------------------------------------------------------
# Chart date
# ---------------------------------------------------------

trend_stats["Chart date"] = (
    trend_stats["Period"].dt.start_time
)


# ---------------------------------------------------------
# Clean existing metrics
# ---------------------------------------------------------

trend_stats["Trips"] = (
    trend_stats["Trips"]
    .fillna(0)
    .astype(int)
)


if "Male % of total" in trend_stats.columns:

    trend_stats["Male % of total"] = (
        trend_stats["Male % of total"]
        .round(1)
    )


if "Sightings per shark" in trend_stats.columns:

    trend_stats["Sightings per shark"] = (
        trend_stats["Sightings per shark"]
        .round(2)
    )


if "Average size" in trend_stats.columns:

    trend_stats["Average size"] = (
        trend_stats["Average size"]
        .round(2)
    )


# ---------------------------------------------------------
# Calculate sharks per trip
# ---------------------------------------------------------

trend_stats["Sharks per trip"] = (
    trend_stats["Total sightings"]
    / trend_stats["Trips"]
)

trend_stats["Sharks per trip"] = (
    trend_stats["Sharks per trip"]
    .replace(
        [float("inf"), float("-inf")],
        pd.NA,
    )
    .round(2)
)

# ---------------------------------------------------------
# Calculate genuinely new sharks
#
# known_sharks already contains one row per identified shark.
# "First sighting" is that shark's earliest recorded sighting.
# ---------------------------------------------------------
first_sightings = known_sharks[
    ["I3S ID", "First sighting"]
].copy()

first_sightings["First sighting"] = pd.to_datetime(
    first_sightings["First sighting"],
    errors="coerce",
)

first_sightings = first_sightings.dropna(
    subset=[
        "I3S ID",
        "First sighting",
    ]
)

if trend_frequency == "Yearly":
    first_sightings["Period"] = (
        first_sightings["First sighting"].dt.to_period("Y")
    )
else:
    first_sightings["Period"] = (
        first_sightings["First sighting"].dt.to_period("W")
    )

new_shark_counts = (
    first_sightings
    .groupby("Period")
    .size()
    .reset_index(name="New sharks")
)

trend_stats = trend_stats.merge(
    new_shark_counts,
    on="Period",
    how="left",
)

trend_stats["New sharks"] = (
    trend_stats["New sharks"]
    .fillna(0)
    .astype(int)
)

trend_stats["New sharks %"] = (
    100
    * trend_stats["New sharks"]
    / trend_stats["Unique sharks"]
)

trend_stats["New sharks %"] = (
    trend_stats["New sharks %"]
    .replace(
        [float("inf"), float("-inf")],
        pd.NA,
    )
    .round(1)
)


# ---------------------------------------------------------
# % of total sightings represented by first-ever sightings
# ---------------------------------------------------------

trend_stats["New sharks %"] = (
    100
    * trend_stats["New sharks"]
    / trend_stats["Total sightings"]
)

trend_stats["New sharks %"] = (
    trend_stats["New sharks %"]
    .replace(
        [float("inf"), float("-inf")],
        pd.NA,
    )
    .round(1)
)

# ---------------------------------------------------------
# % of total sightings that are first-ever shark sightings
# ---------------------------------------------------------

trend_stats["New sharks %"] = (
    100
    * trend_stats["New sharks"]
    / trend_stats["Total sightings"]
)


trend_stats["New sharks %"] = (
    trend_stats["New sharks %"]
    .replace(
        [float("inf"), float("-inf")],
        pd.NA,
    )
    .round(1)
)


# ---------------------------------------------------------
# Prepare chart data
# ---------------------------------------------------------

chart_data = trend_stats.copy()


if trend_frequency == "Yearly":

    chart_data["Chart label"] = (
        chart_data["Chart date"]
        .dt.strftime("%Y")
    )

else:

    chart_data["Chart label"] = (
        chart_data["Chart date"]
        .dt.strftime("%Y-%m-%d")
    )


# ---------------------------------------------------------
# Prepare table
# ---------------------------------------------------------

trend_stats["Period"] = (
    trend_stats["Period"]
    .astype(str)
)


trend_stats = trend_stats[
    [
        "Period",
        "Trips",
        "Total sightings",
        "Unique sharks",
        "New sharks",
        "Sharks per trip",
        "New sharks %",
        "Sightings per shark",
        "Average size",
        "Male % of total",
    ]
]


# ---------------------------------------------------------
# Bar chart function
# ---------------------------------------------------------

def make_bar_chart(
    data,
    value_column,
    title,
    tooltip_format=",.2f",
):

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
                alt.Tooltip(
                    "Period:N",
                    title="Period",
                ),
                alt.Tooltip(
                    f"{value_column}:Q",
                    title=title,
                    format=tooltip_format,
                ),
            ],
        )
        .properties(
            height=280
        )
        .configure_view(
            strokeOpacity=0
        )
    )


# ---------------------------------------------------------
# Charts - row 1
# ---------------------------------------------------------

chart_cols = st.columns(3)


chart_cols[0].subheader("Trips")

chart_cols[0].altair_chart(
    make_bar_chart(
        chart_data,
        "Trips",
        "Trips",
    ),
    use_container_width=True,
)


chart_cols[1].subheader("Total Sightings")

chart_cols[1].altair_chart(
    make_bar_chart(
        chart_data,
        "Total sightings",
        "Total sightings",
    ),
    use_container_width=True,
)


chart_cols[2].subheader("New Sharks Seen")

chart_cols[2].altair_chart(
    make_bar_chart(
        chart_data,
        "New sharks",
        "New sharks seen",
        ",.0f",
    ),
    use_container_width=True,
)


# ---------------------------------------------------------
# Charts - row 2
# ---------------------------------------------------------

second_chart_cols = st.columns(3)


second_chart_cols[0].subheader(
    "Sharks Seen per Trip"
)

second_chart_cols[0].altair_chart(
    make_bar_chart(
        chart_data,
        "Sharks per trip",
        "Sharks per trip",
    ),
    use_container_width=True,
)


second_chart_cols[1].subheader(
    "% of Sharks that are New"
)

second_chart_cols[1].altair_chart(
    make_bar_chart(
        chart_data,
        "New sharks %",
        "% of sightings",
    ),
    use_container_width=True,
)


second_chart_cols[2].subheader(
    "Average Size"
)

second_chart_cols[2].altair_chart(
    make_bar_chart(
        chart_data,
        "Average size",
        "Average size (m)",
    ),
    use_container_width=True,
)


# ---------------------------------------------------------
# Trend table
# ---------------------------------------------------------

st.dataframe(
    trend_stats,
    hide_index=True,
    use_container_width=True,
)



st.write("Mapping columns:")
st.write(mapping_file.columns.tolist())

st.write("Mapping sample:")
st.dataframe(mapping_file.head(20))

st.write("Mapping rows:", len(mapping_file))
st.write(
    "Unique sighting IDs:",
    mapping_file["sighting_id"].nunique()
)

st.write(
    "Raw shark sightings:",
    len(shark_sightings),
)

st.write(
    "Rows after mapping:",
    len(identified_sightings),
)

st.write(
    "Identified sightings:",
    identified_sightings["i3s_id"].notna().sum(),
)

st.write(
    "Unique identified sharks:",
    identified_sightings["i3s_id"].nunique(),
)
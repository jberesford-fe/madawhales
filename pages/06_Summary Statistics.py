import altair as alt
import pandas as pd
import streamlit as st

from app.utils import (
    check_password,
    get_file_from_s3,
)


# ---------------------------------------------------------
# Page setup
# ---------------------------------------------------------

st.set_page_config(
    page_title="Summary Statistics",
    page_icon="🦈",
    layout="wide",
)

if not check_password():
    st.stop()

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


# ---------------------------------------------------------
# Prepare raw shark sightings
# ---------------------------------------------------------

sightings = shark_sightings.copy()

sightings["survey_start"] = pd.to_datetime(
    sightings["survey_start"],
    errors="coerce",
    utc=True,
)

sightings = sightings.dropna(
    subset=["survey_start"]
)


# ---------------------------------------------------------
# Prepare I3S mapping
# ---------------------------------------------------------

id_mapping = mapping_file[
    ["sighting_id", "i3s_id"]
].copy()

id_mapping = id_mapping.dropna(
    subset=["i3s_id"]
)

id_mapping["i3s_id"] = (
    id_mapping["i3s_id"]
    .astype(str)
    .str.strip()
)

id_mapping = id_mapping[
    id_mapping["i3s_id"] != ""
]


# ---------------------------------------------------------
# Check for conflicting mappings
#
# One sighting_id should map to one I3S ID.
# ---------------------------------------------------------

mapping_conflicts = (
    id_mapping
    .groupby("sighting_id")["i3s_id"]
    .nunique()
)

mapping_conflicts = mapping_conflicts[
    mapping_conflicts > 1
]

if not mapping_conflicts.empty:
    st.error(
        f"{len(mapping_conflicts)} sighting IDs are mapped to more than "
        "one I3S ID. Statistics cannot be calculated safely until "
        "these mappings are resolved."
    )

    st.dataframe(
        id_mapping[
            id_mapping["sighting_id"].isin(
                mapping_conflicts.index
            )
        ].sort_values("sighting_id"),
        hide_index=True,
    )

    st.stop()


# One row per sighting_id
id_mapping = id_mapping.drop_duplicates(
    subset=["sighting_id"]
)


# ---------------------------------------------------------
# Attach I3S IDs to sighting-level records
# ---------------------------------------------------------

identified_sightings = sightings.merge(
    id_mapping,
    on="sighting_id",
    how="left",
    validate="many_to_one",
)


# ---------------------------------------------------------
# First-ever sighting date for every identified shark
# ---------------------------------------------------------

first_sighting_dates = (
    identified_sightings
    .dropna(subset=["i3s_id"])
    .groupby("i3s_id")["survey_start"]
    .min()
    .rename("first_sighting")
)


identified_sightings = identified_sightings.merge(
    first_sighting_dates,
    on="i3s_id",
    how="left",
    validate="many_to_one",
)


# ---------------------------------------------------------
# All-time statistics
# ---------------------------------------------------------

total_trips = (
    sightings["trip_id"]
    .dropna()
    .nunique()
)

total_sightings = len(sightings)

unique_sharks = (
    identified_sightings["i3s_id"]
    .dropna()
    .nunique()
)

identified_count = (
    identified_sightings["i3s_id"]
    .notna()
    .sum()
)

if unique_sharks > 0:
    sightings_per_shark = (
        identified_count / unique_sharks
    )
else:
    sightings_per_shark = 0


# Average size
if "size" in identified_sightings.columns:

    size_values = pd.to_numeric(
        identified_sightings["size"],
        errors="coerce",
    )

    average_size = size_values.mean()

else:
    average_size = float("nan")


# Sex ratio
if "sex" in identified_sightings.columns:

    sex_values = (
        identified_sightings["sex"]
        .astype(str)
        .str.lower()
        .str.strip()
    )

    male_count = (sex_values == "male").sum()
    female_count = (sex_values == "female").sum()

    known_sex_total = male_count + female_count

    if known_sex_total > 0:
        male_pct = (
            100 * male_count / known_sex_total
        )
        female_pct = (
            100 * female_count / known_sex_total
        )
    else:
        male_pct = 0
        female_pct = 0

else:
    male_pct = 0
    female_pct = 0


# ---------------------------------------------------------
# Display all-time statistics
# ---------------------------------------------------------

st.subheader("All Time")

st.caption(
    "A quick snapshot of the full shark sighting dataset."
)

metric_1, metric_2, metric_3, metric_4, metric_5 = st.columns(5)

metric_1.metric(
    "Total trips",
    f"{total_trips:,}",
)

metric_2.metric(
    "Total sightings",
    f"{total_sightings:,}",
)

metric_3.metric(
    "Unique identified sharks",
    f"{unique_sharks:,}",
)

metric_4.metric(
    "Sightings per identified shark",
    f"{sightings_per_shark:.2f}",
)

if pd.notna(average_size):
    metric_5.metric(
        "Average size",
        f"{average_size:.2f} m",
    )
else:
    metric_5.metric(
        "Average size",
        "—",
    )


detail_1, detail_2 = st.columns(2)

detail_1.metric(
    "Male % of known sex",
    f"{male_pct:.1f}%",
)

detail_2.metric(
    "Female % of known sex",
    f"{female_pct:.1f}%",
)


# ---------------------------------------------------------
# Trends
# ---------------------------------------------------------

st.subheader("Trends")

trend_frequency = st.radio(
    "View trends by",
    ["Yearly", "Weekly"],
    horizontal=True,
)


# ---------------------------------------------------------
# Assign every sighting to a period
# ---------------------------------------------------------

trend_data = identified_sightings.copy()

if trend_frequency == "Yearly":

    trend_data["Period"] = (
        trend_data["survey_start"]
        .dt.to_period("Y")
    )

    trend_data["First period"] = (
        trend_data["first_sighting"]
        .dt.to_period("Y")
    )

else:

    trend_data["Period"] = (
        trend_data["survey_start"]
        .dt.to_period("W")
    )

    trend_data["First period"] = (
        trend_data["first_sighting"]
        .dt.to_period("W")
    )


# ---------------------------------------------------------
# Trips per period
# ---------------------------------------------------------

trip_stats = (
    trend_data
    .groupby("Period")["trip_id"]
    .nunique()
    .reset_index(name="Trips")
)


# ---------------------------------------------------------
# Total sightings per period
# ---------------------------------------------------------

total_stats = (
    trend_data
    .groupby("Period")
    .size()
    .reset_index(name="Total sightings")
)


# ---------------------------------------------------------
# Identified sightings per period
# ---------------------------------------------------------

identified_stats = (
    trend_data
    .dropna(subset=["i3s_id"])
    .groupby("Period")
    .size()
    .reset_index(name="Identified sightings")
)


# ---------------------------------------------------------
# Unique identified sharks encountered per period
# ---------------------------------------------------------

unique_stats = (
    trend_data
    .dropna(subset=["i3s_id"])
    .groupby("Period")["i3s_id"]
    .nunique()
    .reset_index(name="Unique sharks")
)


# ---------------------------------------------------------
# Genuinely new sharks per period
#
# A shark is new only in the period containing its
# first-ever recorded sighting.
# ---------------------------------------------------------

new_shark_rows = (
    trend_data
    .dropna(
        subset=[
            "i3s_id",
            "First period",
        ]
    )
)

new_shark_rows = new_shark_rows[
    new_shark_rows["Period"]
    == new_shark_rows["First period"]
]


new_stats = (
    new_shark_rows
    .groupby("Period")["i3s_id"]
    .nunique()
    .reset_index(name="New sharks")
)


# ---------------------------------------------------------
# Average size per period
# ---------------------------------------------------------

trend_data["size_numeric"] = pd.to_numeric(
    trend_data["size"],
    errors="coerce",
) if "size" in trend_data.columns else pd.NA


size_stats = (
    trend_data
    .groupby("Period")["size_numeric"]
    .mean()
    .reset_index(name="Average size")
)


# ---------------------------------------------------------
# Sex ratio per period
# ---------------------------------------------------------

if "sex" in trend_data.columns:

    trend_data["sex_clean"] = (
        trend_data["sex"]
        .astype(str)
        .str.lower()
        .str.strip()
    )

    sex_stats = (
        trend_data
        .groupby("Period")
        .agg(
            male_count=(
                "sex_clean",
                lambda x: (x == "male").sum(),
            ),
            female_count=(
                "sex_clean",
                lambda x: (x == "female").sum(),
            ),
        )
        .reset_index()
    )

    sex_denominator = (
        sex_stats["male_count"]
        + sex_stats["female_count"]
    )

    sex_stats["Male % of total"] = (
        100
        * sex_stats["male_count"]
        / sex_denominator
    )

    sex_stats = sex_stats[
        [
            "Period",
            "Male % of total",
        ]
    ]

else:

    sex_stats = pd.DataFrame(
        columns=[
            "Period",
            "Male % of total",
        ]
    )


# ---------------------------------------------------------
# Combine trend statistics
# ---------------------------------------------------------

trend_stats = trip_stats.merge(
    total_stats,
    on="Period",
    how="outer",
)

trend_stats = trend_stats.merge(
    identified_stats,
    on="Period",
    how="outer",
)

trend_stats = trend_stats.merge(
    unique_stats,
    on="Period",
    how="outer",
)

trend_stats = trend_stats.merge(
    new_stats,
    on="Period",
    how="outer",
)

trend_stats = trend_stats.merge(
    size_stats,
    on="Period",
    how="outer",
)

trend_stats = trend_stats.merge(
    sex_stats,
    on="Period",
    how="outer",
)

trend_stats = trend_stats.sort_values(
    "Period"
)


# ---------------------------------------------------------
# Fill counts
# ---------------------------------------------------------

count_columns = [
    "Trips",
    "Total sightings",
    "Identified sightings",
    "Unique sharks",
    "New sharks",
]

for column in count_columns:

    trend_stats[column] = (
        trend_stats[column]
        .fillna(0)
        .astype(int)
    )


# ---------------------------------------------------------
# Derived metrics
# ---------------------------------------------------------

trend_stats["Sharks per trip"] = (
    trend_stats["Total sightings"]
    / trend_stats["Trips"]
)

trend_stats["Sightings per shark"] = (
    trend_stats["Identified sightings"]
    / trend_stats["Unique sharks"]
)

trend_stats["New sharks %"] = (
    100
    * trend_stats["New sharks"]
    / trend_stats["Unique sharks"]
)


# ---------------------------------------------------------
# Clean derived metrics
# ---------------------------------------------------------

for column in [
    "Sharks per trip",
    "Sightings per shark",
    "New sharks %",
]:

    trend_stats[column] = (
        trend_stats[column]
        .replace(
            [
                float("inf"),
                float("-inf"),
            ],
            pd.NA,
        )
    )


trend_stats["Sharks per trip"] = (
    trend_stats["Sharks per trip"]
    .round(2)
)

trend_stats["Sightings per shark"] = (
    trend_stats["Sightings per shark"]
    .round(2)
)

trend_stats["New sharks %"] = (
    trend_stats["New sharks %"]
    .round(1)
)

trend_stats["Average size"] = (
    trend_stats["Average size"]
    .round(2)
)

trend_stats["Male % of total"] = (
    trend_stats["Male % of total"]
    .round(1)
)


# ---------------------------------------------------------
# Chart labels
# ---------------------------------------------------------

trend_stats["Chart date"] = (
    trend_stats["Period"]
    .dt.start_time
)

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


chart_data["Period label"] = (
    chart_data["Period"]
    .astype(str)
)


# ---------------------------------------------------------
# Bar chart helper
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
                    "Period label:N",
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
        ",.0f",
    ),
    use_container_width=True,
)


chart_cols[1].subheader("Total Sightings")

chart_cols[1].altair_chart(
    make_bar_chart(
        chart_data,
        "Total sightings",
        "Total sightings",
        ",.0f",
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
        "% of sharks encountered",
        ".1f",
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
# Table
# ---------------------------------------------------------

display_table = trend_stats.copy()

display_table["Period"] = (
    display_table["Period"]
    .astype(str)
)


display_table = display_table[
    [
        "Period",
        "Trips",
        "Total sightings",
        "Identified sightings",
        "Unique sharks",
        "New sharks",
        "Sharks per trip",
        "New sharks %",
        "Sightings per shark",
        "Average size",
        "Male % of total",
    ]
]


st.dataframe(
    display_table,
    hide_index=True,
    use_container_width=True,
)
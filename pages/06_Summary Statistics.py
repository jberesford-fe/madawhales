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

all_time_stats = get_summary_stats(known_sharks.copy(), frequency="All Time").reset_index()
all_time_row = all_time_stats.iloc[0]

st.subheader("All Time")
st.caption("A quick snapshot of the full identified shark dataset.")

metric_1, metric_2, metric_3, metric_4 = st.columns(4)
metric_1.metric("Total sightings", f"{int(all_time_row['Total sightings']):,}")
metric_2.metric("Unique sharks", f"{int(all_time_row['Unique sightings']):,}")
metric_3.metric("Sightings per shark", f"{all_time_row['Sightings per shark']:.2f}")
metric_4.metric("Average size", f"{all_time_row['Average size']:.2f} m")

detail_1, detail_2 = st.columns(2)
detail_1.metric("Male % of total", f"{all_time_row['Male % of total']:.1f}%")
detail_2.metric(
    "Female % of total",
    f"{100 - all_time_row['Male % of total']:.1f}%"
)

all_time_table = pd.DataFrame(
    [
        {
            "Period": "All Time",
            "Total sightings": int(all_time_row["Total sightings"]),
            "Unique sharks": int(all_time_row["Unique sightings"]),
            "Sightings per shark": round(float(all_time_row["Sightings per shark"]), 2),
            "Average size (m)": round(float(all_time_row["Average size"]), 2),
            "Male % of total": round(float(all_time_row["Male % of total"]), 1),
        }
    ]
)
st.dataframe(all_time_table, hide_index=True, use_container_width=True)

st.subheader("Trends")
trend_frequency = st.radio(
    "View trend table by",
    ["Yearly", "Weekly"],
    horizontal=True,
)

trend_stats = get_summary_stats(known_sharks.copy(), frequency=trend_frequency).reset_index()
trend_stats = trend_stats.rename(columns={"Unique sightings": "Unique sharks"})

if "Period" in trend_stats.columns:
    trend_stats["Period"] = trend_stats["Period"].astype(str)

if "Male % of total" in trend_stats.columns:
    trend_stats["Male % of total"] = trend_stats["Male % of total"].round(1)

if "Sightings per shark" in trend_stats.columns:
    trend_stats["Sightings per shark"] = trend_stats["Sightings per shark"].round(2)

if "Average size" in trend_stats.columns:
    trend_stats["Average size"] = trend_stats["Average size"].round(2)

st.dataframe(trend_stats, hide_index=True, use_container_width=True)

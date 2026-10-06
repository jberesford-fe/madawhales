from datetime import datetime, timedelta
import pandas as pd
import streamlit as st

from app.utils import (check_password, filter_df_on_dates, get_file_from_s3,
                       mapUpdateClassified, mapUpdateUnClassified)

if not check_password():
    st.stop()  # Do not continue if check_password is not True.


st.set_page_config(layout="wide")

st.title("All Classified Sightings")
st.write(
    """This page shows all sightings that have been through the classifier
      form. It includes duplicates and unusable sightings."""
)

mapping_file = get_file_from_s3(
    bucket_name="mada-whales-python",
    object_key="files/mapping_testset.parquet",
)

shark_sightings = get_file_from_s3(
    bucket_name="mada-whales-python", object_key="sharks/sightings.parquet"
)

form_selection = st.radio(
    "Select a dataset", ["Classified sightings", "Unusable sightings"], index=0
)

one_year_ago = datetime.now() - timedelta(days=365)
start_date = st.date_input("Start date", value=one_year_ago)
end_date = st.date_input("End date", value="today", min_value=start_date)

if form_selection == "Classified sightings":
    df = mapUpdateClassified(shark_sightings, mapping_file)
elif form_selection == "Unusable sightings":
    df = mapUpdateUnClassified(shark_sightings, mapping_file)
else:
    st.write("No data available")


df = filter_df_on_dates(df, start_date, end_date)

st.dataframe(df.reset_index(drop=True))


scar_check = shark_sightings[
    [
        "survey_start",
        "sighting_id",
        "scars",
        "scar_examined",
        "scar_source",
        "scar_regions_examined",
        "scar_exam_status",
    ]
].copy()

scar_check["survey_start"] = pd.to_datetime(
    scar_check["survey_start"],
    errors="coerce",
)

scar_check = scar_check.sort_values(
    "survey_start",
    ascending=False,
)

st.dataframe(
    scar_check.head(30),
    hide_index=True,
)


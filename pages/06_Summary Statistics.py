import streamlit as st
from pandas._typing import Frequency

from app.utils import (check_password, get_file_from_s3, get_summary_stats,
                       mapUpdateKnownSharks)

if not check_password():
    st.stop()  # Do not continue if check_password is not True.ga 


st.title("Summary Statistics")

raw_select = st.radio("Select a dataset", ["All Time", "Yearly", "Weekly"])


mapping_file = get_file_from_s3(
    bucket_name="mada-whales-python",
    object_key="files/mapping_testset.parquet",
)

shark_sightings = get_file_from_s3(
    bucket_name="mada-whales-python", object_key="sharks/sightings.parquet"
)

known_sharks = mapUpdateKnownSharks(shark_sightings, mapping_file)

summary_stats = get_summary_stats(known_sharks, frequency = raw_select)

st.dataframe(summary_stats)

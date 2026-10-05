from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

from app.utils import (
    align_dataframe_columns,
    check_password,
    filter_df_on_dates,
    get_file_from_s3,
    unique_trips_from_sightings,
)

if not check_password():
    st.stop()  # Do not continue if check_password is not True.


st.set_page_config(layout="wide")

# Get data #
shark_sightings = get_file_from_s3(
    bucket_name="mada-whales-python", object_key="sharks/sightings.parquet"
)

megaf_sightings = get_file_from_s3(
    bucket_name="mada-whales-python", object_key="megaf/sightings.parquet"
)

chasse_sightings = get_file_from_s3(
    bucket_name="mada-whales-python", object_key="chasse/sightings.parquet"
)

trip_counts = get_file_from_s3(
    bucket_name="mada-whales-python", object_key="sharks/trips.parquet"
)


def dataset_summary(name, df):
    dates = pd.to_datetime(df["survey_start"], errors="coerce", utc=True).dropna()
    min_date = dates.min().date() if not dates.empty else None
    max_date = dates.max().date() if not dates.empty else None
    return f"{name}:rows={len(df)} min={min_date} max={max_date}"


print(
    "RAW_PAGE_DEBUG %s | %s | %s | %s"
    % (
        dataset_summary("sharks", shark_sightings),
        dataset_summary("megaf", megaf_sightings),
        dataset_summary("chasse", chasse_sightings),
        dataset_summary("trips", trip_counts),
    )
)

st.title("About Page")
st.write(
    """This is the About Page.
    Here you can share information about your app or project."""
)

one_year_ago = datetime.now() - timedelta(days=365)
start_date = st.date_input("Start date", value=one_year_ago)
end_date = st.date_input("End date", value="today", min_value=start_date)

cols_sharks = [
    "trip_id",
    "survey_start",
    "username",
    "observer",
    "operator",
    "guide",
    "day_type",
    "meteo",
    "sea_state",
    "visibility",
    "meduses",
    "salpes",
    "krill",
    "trichodesmium",
    "mise_a_leau",
    "sst",
    "second_observer",
    "meteo_end",
    "boats_total",
    "boats_total_notes",
    "gopro",
    "third_party_date",
    "sea_state_end",
    "guide_other",
    "start",
    "end",
    "deviceid",
    "tablet_name",
    "sighting_number",
    "sighting_id",
    "left_id",
    "right_id",
    "shark_geo",
    "sex",
    "sex_pic",
    "size",
    "scars",
    "scar_number",
    "localisation",
    "taille_chasse",
    "behaviour",
    "code_of_conduct",
    "boats_min",
    "boats_max",
    "end_encounter",
    "biopsy",
    "tag",
    "drone",
    "prey",
    "tag_no",
    "shark_name_known",
    "sighting_start_time",
    "surrounding_animals",
    "surrounding_objects",
    "taille_chasse_fish",
    "compactness",
    "avoidance_behaviour",
    "fish_notes",
    "avoidance_behaviour_other",
    "biopsy_number",
    "prey_tube_number",
    "balise",
    "nom_du_bateau_en_faute",
    "chasse_id",
    "chasse_geo",
    "rb_in_chasse",
    "sighting_observer",
    "tag_deployed",
    "prey_bio_tube_no",
]

cols_megaf = [
    "trip_id",
    "survey_start",
    "username",
    "observer",
    "operator",
    "guide",
    "day_type",
    "meteo",
    "sea_state",
    "visibility",
    "meduses",
    "salpes",
    "krill",
    "trichodesmium",
    "mise_a_leau",
    "sst",
    "second_observer",
    "meteo_end",
    "boats_total",
    "boats_total_notes",
    "gopro",
    "third_party_date",
    "sea_state_end",
    "guide_other",
    "start",
    "end",
    "deviceid",
    "tablet_name",
    "megaf_number",
    "megaf_id",
    "espece",
    "megaf_count",
    "megaf_notes",
    "espece_other",
    "megaf_geo",
    "dauphin_notes",
    "sighting_number",
    "chasse_id",
    "chasse_geo",
    "rb_in_chasse",
]

cols_chasse = [
    "trip_id",
    "survey_start",
    "username",
    "observer",
    "operator",
    "guide",
    "day_type",
    "meteo",
    "sea_state",
    "visibility",
    "sst",
    "tablet_name",
    "sighting_number",
    "sighting_id",
    "chasse_id",
    "rb_in_chasse",
    "localisation",
    "taille_chasse",
    "taille_chasse_fish",
    "shark_geo",
    "chasse_geo",
    "left_id",
    "right_id",
    "sex",
    "size",
    "scars",
    "behaviour",
    "boats_min",
    "boats_max",
    "end_encounter",
    "surrounding_animals",
    "surrounding_objects",
    "fish_notes",
]

trip_cols = [
    "trip_id",
    "survey_start",
    "observer",
    "operator",
    "guide",
    "day_type",
    "meteo",
    "sea_state",
    "visibility",
    "meduses",
    "salpes",
    "krill",
    "trichodesmium",
    "mise_a_leau",
    "sst",
    "second_observer",
    "meteo_end",
    "boats_total",
    "boats_total_notes",
    "gopro",
    "third_party_date",
    "sea_state_end",
    "guide_other",
    "tablet_name",
]

raw_select = st.radio(
    "Select a dataset", ["Sharks", "Megafauna", "Chasse", "Trip Details"]
)

if raw_select == "Sharks":
    st.dataframe(
        align_dataframe_columns(
            filter_df_on_dates(
                shark_sightings, start_date, end_date
            )
            .sort_values(
                "survey_start",
                ascending=False,
                na_position="last",
            )
            .reset_index(drop=True),
            cols_sharks,
        ),
        hide_index=True,
    )

elif raw_select == "Megafauna":
    st.dataframe(
        align_dataframe_columns(
            filter_df_on_dates(
                megaf_sightings, start_date, end_date
            )
            .sort_values(
                "survey_start",
                ascending=False,
                na_position="last",
            )
            .reset_index(drop=True),
            cols_megaf,
        ),
        hide_index=True,
    )

elif raw_select == "Chasse":
    st.caption(
        "This view includes chasse records, including rows where no shark was seen."
    )

    st.dataframe(
        align_dataframe_columns(
            filter_df_on_dates(
                chasse_sightings, start_date, end_date
            )
            .sort_values(
                "survey_start",
                ascending=False,
                na_position="last",
            )
            .reset_index(drop=True),
            cols_chasse,
        ),
        hide_index=True,
    )

elif raw_select == "Trip Details":
    trips = unique_trips_from_sightings(trip_counts, trip_cols)

    st.dataframe(
        align_dataframe_columns(
            filter_df_on_dates(
                trips, start_date, end_date
            )
            .sort_values(
                "survey_start",
                ascending=False,
                na_position="last",
            )
            .reset_index(drop=True),
            trip_cols,
        ),
        hide_index=True,
    )
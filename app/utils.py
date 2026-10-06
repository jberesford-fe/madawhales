import hmac
import json
import os
from io import BytesIO

import boto3
import numpy as np
import pandas as pd
import requests
import streamlit as st

from app.secrets import check_credentials


# Password checking
def check_password() -> bool:
    """Returns True if the user entered a correct username/password."""

    def password_entered():
        ok = check_credentials(
            st.session_state.get("username", ""),
            st.session_state.get("password", ""),
        )
        st.session_state["password_correct"] = bool(ok)
        # don't keep creds in session
        st.session_state.pop("username", None)
        st.session_state.pop("password", None)

    # already authenticated this session
    if st.session_state.get("password_correct", False):
        return True

    # render form
    with st.form("Credentials"):
        st.text_input("Username", key="username")
        st.text_input("Password", type="password", key="password")
        st.form_submit_button("Log in", on_click=password_entered)

    if (
        "password_correct" in st.session_state
        and not st.session_state["password_correct"]
    ):
        st.error("😕 User not known or password incorrect")
    return False


# Raw data import
def import_data_from_api():
    base_url = "https://kf.kobotoolbox.org/api/v2/assets"
    form_id = "aJ5NwkApvziLAUE7i9eHcn"

    url = f"{base_url}/{form_id}/data.json?limit=1000"

    # Get Kobo API token from Hugging Face secret
    token = os.environ.get("KOBO_API_TOKEN")

    if not token:
        raise RuntimeError(
            "KOBO_API_TOKEN is not configured. "
            "Add it as a Secret in your Hugging Face Space settings."
        )

    headers = {
        "Authorization": f"Token {token}"
    }

    results = []
    next_url = url

    while next_url:
        response = requests.get(
            next_url,
            headers=headers,
            timeout=60
        )

        response.raise_for_status()

        data = response.json()

        results.extend(data.get("results", []))
        next_url = data.get("next")

    return results


def import_tablet_ids_from_csv():
    return pd.read_csv("data/tablet_ids.csv")

def convert_json_to_dataframe(results, tablet_ids):
    """_summary_

    Args:
        results (_type_): _description_
        tablet_ids (_type_): _description_
    """
    df = pd.DataFrame(results)
    df = pd.json_normalize(results)
    df.columns = df.columns.str.replace("Faune/", "", regex=False)
    df = pd.merge(df, tablet_ids, on="client_identifier", how="left")
    df.drop(columns=["trichodesmium_pct"], inplace=True)

    df_exploded = df.explode("sighting_repeat")
    df_sightings = pd.json_normalize(df_exploded["sighting_repeat"])
    df_exploded = df_exploded.drop(columns=["sighting_repeat"]).reset_index(drop=True)
    all_sightings = pd.concat([df_exploded, df_sightings], axis=1)

    all_sightings.columns = all_sightings.columns.str.replace(
        "sighting_repeat/", "", regex=True
    )

    # ---------------------------------------------------------
    # 2026 scar fields
    # ---------------------------------------------------------

    # Cleaner dashboard-friendly versions of the new Kobo fields
    all_sightings["scar_examined"] = all_sightings.get(
        "scar_module/examined",
        pd.Series(pd.NA, index=all_sightings.index),
    )

    all_sightings["scar_source"] = all_sightings.get(
        "scar_module/scar_source",
        pd.Series(pd.NA, index=all_sightings.index),
    )

    all_sightings["scar_regions_examined"] = all_sightings.get(
        "scar_module/regions_examined_codes",
        pd.Series(pd.NA, index=all_sightings.index),
    )

    all_sightings["scar_exam_status"] = all_sightings.get(
        "scar_module/exam_status",
        pd.Series(pd.NA, index=all_sightings.index),
    )

    # Keep one consistent "scars" yes/no field across all years:
    # old forms -> scars
    # 2026 form -> scar_module/scars_present

    old_scars = all_sightings.get(
        "scars",
        pd.Series(pd.NA, index=all_sightings.index),
    )

    new_scars = all_sightings.get(
        "scar_module/scars_present",
        pd.Series(pd.NA, index=all_sightings.index),
    )

    all_sightings["scars"] = new_scars.combine_first(old_scars)

    # ---------------------------------------------------------
    # Existing processing continues as before
    # ---------------------------------------------------------

    all_sightings = all_sightings.rename(columns={"shark_uuid": "sighting_id"})

    all_sightings["sighting_id"] = (
        all_sightings["sighting_id"]
        .str.replace("uuid:", "", regex=False)
        .str[:13]
    )

    numbers = [
        "meteo",
        "sst",
        "sea_state",
        "trichodesmium_pct",
    ]

    for col in numbers:
        if col in all_sightings.columns:
            all_sightings[col] = pd.to_numeric(
                all_sightings[col],
                errors="coerce",
            )

    if "start" in all_sightings.columns:
        all_sightings["start"] = pd.to_datetime(
            all_sightings["start"]
        )

    dates = [
        "survey_start",
        "survey_end",
        "start",
        "end",
    ]

    for col in dates:
        if col in all_sightings.columns:
            all_sightings[col] = pd.to_datetime(
                all_sightings[col],
                errors="coerce",
            )

    if "survey_start" not in all_sightings.columns:
        all_sightings["survey_start"] = pd.NaT

    if "start" in all_sightings.columns:
        all_sightings["survey_start"] = all_sightings[
            "survey_start"
        ].fillna(
            all_sightings["start"]
        )

    all_sightings.rename(
        columns={
            "_id": "trip_id",
            "shark_uuid": "sighting_id",
        },
        inplace=True,
    )

    all_sightings["sighting_id"] = (
        all_sightings["sighting_id"]
        .str.removeprefix("uuid:")
    )

    if "megaf_id" in all_sightings.columns:
        all_sightings["megaf_id"] = (
            all_sightings["megaf_id"]
            .str.removeprefix("uuid:")
        )

    return all_sightings, df


def unique_trips_from_sightings(trip_counts, trip_cols):
    """Take the sightings data, pull out trip info and drop duplicates

    Args:
        trip_counts (df): dataframe of sightings
    """
    trips = trip_counts.rename(columns={"_id": "trip_id"})

    return trips.reindex(columns=trip_cols).drop_duplicates().reset_index(drop=True)


def split_sightings_shark_megaf(all_sightings):
    """_summary_

    Args:
        all_sightings (_type_): _description_
    """
    # Split the data into three dataframes
    shark_sightings = all_sightings[
        (all_sightings["megaf_or_shark"].isin(["shark", "chasse"]))
        & all_sightings["sighting_id"].notna()
    ]

    # Filter for megafauna sightings where 'megaf_or_shark' is "megaf"
    megaf_sightings = all_sightings[all_sightings["megaf_or_shark"] == "megaf"]

    # Keep chasse as its own dataset so raw data can show chasse-only records too.
    chasse_sightings = all_sightings[all_sightings["megaf_or_shark"] == "chasse"]

    return shark_sightings, megaf_sightings, chasse_sightings


def filter_df_on_dates(df, start_date, end_date):
    """_summary_

    Args:
        df (_type_): _description_
        start_date (_type_): _description_
        end_date (_type_): _description_
    """
    # df_no_nan = df[~df.survey_start.isna()]

    df["survey_start"] = pd.to_datetime(df.survey_start, utc=True)

    df["survey_start"] = df["survey_start"].dt.date

    df_filtered_dates = df[
        (df["survey_start"] >= start_date) & (df["survey_start"] <= end_date)
    ]

    return df_filtered_dates


def align_dataframe_columns(df, columns):
    """Return a copy with a stable column set and ordering."""
    return df.reindex(columns=columns)


@st.cache_resource
def get_s3_client():
    # Optional: fast fail if env vars are missing (nice UX, no network)
    required = ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_DEFAULT_REGION"]
    missing = [k for k in required if not os.environ.get(k)]
    if missing:
        raise RuntimeError(f"Missing AWS env vars: {', '.join(missing)}")

    # Strong check: validates creds actually work (one network call, cached)
    boto3.client("sts").get_caller_identity()

    return boto3.client("s3")


# Amazon s3 interactions
def get_file_from_s3(bucket_name, object_key):
    try:
        s3 = get_s3_client()
    except Exception as e:
        st.error("AWS not configured correctly.")
        st.exception(e)
        st.stop()

    buffer = BytesIO()
    s3.download_fileobj(bucket_name, object_key, buffer)
    buffer.seek(0)
    return pd.read_parquet(buffer)


def push_df_to_s3(bucket_name, object_key, dataframe):
    try:
        s3 = get_s3_client()
    except Exception as e:
        st.error("AWS not configured correctly.")
        st.exception(e)
        st.stop()

    parquet_buffer = BytesIO()
    dataframe.to_parquet(parquet_buffer, index=False)

    s3.put_object(
        Bucket=bucket_name,
        Key=object_key,
        Body=parquet_buffer.getvalue(),
        ContentType="application/octet-stream",
    )


def map_un_classified_sharks(shark_sightings, mapping_file):
    """
    Args:
        shark_sightings (df): dataframe pulled from s3
        mapping_file (_type_): dataframe pulled from s3

    Returns:
        df: all sharks for which we have not yet assigned an I³S ID
    """
    uc = pd.merge(shark_sightings, mapping_file, on="sighting_id", how="outer")

    uc = uc[uc["left_id"] == "yes"]
    uc["t"] = uc.groupby("sighting_id")["sighting_id"].transform("size")
    uc = uc[uc["t"] == 1]
    uc = uc[uc["i3s_id"].isna() | (uc["i3s_id"] == "")]
    uc = uc[~uc["no_id_reason"].isin(["unusable_sighting"])]
    uc["date"] = pd.to_datetime(uc["survey_start"])
    uc["date"] = uc["date"].dt.date

    uc = uc[
        [
            "sighting_id",
            "date",
            "tablet_name",
            "observer",
            "operator",
            "trip_id",
            "sighting_number",
            "sex",
            "size",
            "scars",
            "shark_name_known",
            "no_id_reason",
            "surrounding_objects",
        ]
    ]
    uc = uc.rename(columns={"surrounding_objects": "notes"})

    return uc


def process_classifier_form_and_push_S3(
    sighting_id, i3s_id, no_id_reason, bucket_name, object_key
):
    new_row = pd.DataFrame(
        {
            "sighting_id": [sighting_id],
            "i3s_id": [i3s_id],
            "no_id_reason": [no_id_reason],
        }
    )
    existing_mapping = get_file_from_s3(
        bucket_name,
        object_key,
    )
    combined_map = pd.concat([existing_mapping, new_row], ignore_index=True)

    push_df_to_s3(
        bucket_name,
        object_key,
        dataframe=combined_map,
    )
    st.session_state["i3s_id"] = ""

    return combined_map


def process_classifier_form_and_delete_from_S3(sighting_id, bucket_name, object_key):
    # Fetch the existing data from S3
    existing_mapping = get_file_from_s3(
        bucket_name,
        object_key,
    )

    # Remove the row where sighting_id matches
    updated_map = existing_mapping[existing_mapping["sighting_id"] != sighting_id]

    # Push the updated DataFrame back to S3
    push_df_to_s3(
        bucket_name,
        object_key,
        dataframe=updated_map,
    )

    return updated_map


def add_sighting_coordinates(df):
    geo_source = None
    for candidate in ["shark_geo", "chasse_geo"]:
        if candidate in df.columns:
            geo_source = candidate
            break

    if geo_source is None:
        df["latitude"] = np.nan
        df["longitude"] = np.nan
        return df

    coords = df[geo_source].fillna("").astype(str).str.split()
    df["latitude"] = pd.to_numeric(coords.str[0], errors="coerce")
    df["longitude"] = pd.to_numeric(coords.str[1], errors="coerce")

    return df


# Classified sightings page
def mapUpdateClassified(shark_sightings, mapping):
    result = pd.merge(
        shark_sightings,
        mapping,
        on="sighting_id",
        how="outer",
    )

    # -----------------------------------------------------
    # Keep classified sharks
    # -----------------------------------------------------

    mask = (
        result["i3s_id"]
        .str.match(r"^MD-\d{3}$")
        .fillna(False)
    )

    result = result[mask].copy()


    # -----------------------------------------------------
    # Clean date
    # -----------------------------------------------------

    result["survey_start"] = pd.to_datetime(
        result["survey_start"],
        errors="coerce",
    )

    result["survey_start"] = (
        result["survey_start"]
        .dt.date
    )


    # -----------------------------------------------------
    # Add latitude / longitude
    # -----------------------------------------------------

    result = add_sighting_coordinates(result)


    # -----------------------------------------------------
    # Create one scars field that works across form versions
    #
    # Old form:
    #     scars
    #
    # 2026 form:
    #     scar_module/scars_present
    #
    # Prefer the new field when it exists, otherwise fall
    # back to the old scars field.
    # -----------------------------------------------------

    old_scars = (
        result["scars"].copy()
        if "scars" in result.columns
        else pd.Series(
            pd.NA,
            index=result.index,
        )
    )

    new_scars = (
        result["scar_module/scars_present"].copy()
        if "scar_module/scars_present" in result.columns
        else pd.Series(
            pd.NA,
            index=result.index,
        )
    )

    result["scars"] = (
        new_scars
        .combine_first(old_scars)
    )


    # -----------------------------------------------------
    # Columns to show
    # -----------------------------------------------------

    columns = [
        "sighting_id",
        "i3s_id",
        "survey_start",
        "longitude",
        "latitude",
        "tablet_name",
        "observer",
        "operator",
        "trip_id",
        "sighting_number",
        "sex",
        "size",

        # Combined old + new scars yes/no field
        "scars",

        # New 2026 scar module
        "scar_module/exam_status",
        "scar_module/examined",
        "scar_module/scar_source",
        "scar_module/regions_examined_codes",

        # Existing biopsy fields
        "biopsy",
        "biopsy_number",

        # Existing tag fields
        "tag",
        "tag_no",
        "tag_deployed",

        # New 2026 tag type
        # Will simply be blank until it appears in Kobo data
        "tag_type",
    ]


    # reindex means missing columns become blank rather than
    # causing a KeyError
    return result.reindex(
        columns=columns
    )


def mapUpdateUnClassified(shark_sightings, mapping):
    result = pd.merge(
        shark_sightings,
        mapping,
        on="sighting_id",
        how="outer",
    )


    # -----------------------------------------------------
    # Keep sightings that do NOT have a valid MD-### ID
    # -----------------------------------------------------

    result = result[
        ~result["i3s_id"]
        .str.match(
            r"^MD-\d{3}$",
            na=False,
        )
    ].copy()


    # -----------------------------------------------------
    # Clean date
    # -----------------------------------------------------

    result["survey_start"] = pd.to_datetime(
        result["survey_start"],
        errors="coerce",
    )

    result["survey_start"] = (
        result["survey_start"]
        .dt.date
    )


    # -----------------------------------------------------
    # Add latitude / longitude
    # -----------------------------------------------------

    result = add_sighting_coordinates(result)


    # -----------------------------------------------------
    # Create one scars field that works across form versions
    # -----------------------------------------------------

    old_scars = (
        result["scars"].copy()
        if "scars" in result.columns
        else pd.Series(
            pd.NA,
            index=result.index,
        )
    )

    new_scars = (
        result["scar_module/scars_present"].copy()
        if "scar_module/scars_present" in result.columns
        else pd.Series(
            pd.NA,
            index=result.index,
        )
    )

    result["scars"] = (
        new_scars
        .combine_first(old_scars)
    )


    # -----------------------------------------------------
    # Columns to show
    # -----------------------------------------------------

    columns = [
        "sighting_id",
        "left_id",
        "survey_start",
        "longitude",
        "latitude",
        "tablet_name",
        "observer",
        "operator",
        "trip_id",
        "sighting_number",
        "sex",
        "size",

        # Combined old + new scars yes/no field
        "scars",

        # New 2026 scar module
        "scar_module/exam_status",
        "scar_module/examined",
        "scar_module/scar_source",
        "scar_module/regions_examined_codes",

        # Existing biopsy fields
        "biopsy",
        "biopsy_number",

        # Existing tag fields
        "tag",
        "tag_no",
        "tag_deployed",

        # New 2026 tag type
        "tag_type",
    ]


    return result.reindex(
        columns=columns
    )


# Unique shark sightings page
def mapUpdateKnownSharks(shark_sightings, mapping):
    mapping_filtered = mapping[
        ~mapping["no_id_reason"].isin(["advice_needed", "unusable_sighting"])
    ]

    merged_data = pd.merge(
        shark_sightings, mapping_filtered, on="sighting_id", how="outer"
    )
    mask = merged_data["i3s_id"].str.match(r"^MD-\d{3}").fillna(False)
    merged_data = merged_data[mask]
    merged_data["survey_start"] = pd.to_datetime(merged_data["survey_start"])
    merged_data["survey_start"] = merged_data["survey_start"].dt.date

    merged_data["size"] = pd.to_numeric(merged_data["size"], errors="coerce").round(2)

    merged_data["survey_start"] = pd.to_datetime(merged_data["survey_start"])

    grouped = (
        merged_data.groupby("i3s_id")
        .agg(
            {
                "size": lambda x: round(np.nanmean(x), 2),
                "sex": lambda x: (
                    pd.Series.mode(x.dropna())[0]
                    if not pd.Series.mode(x.dropna()).empty
                    else "Undetermined"
                ),
                "scars": lambda x: "yes" if "yes" in x.values else "no",
                "left_id": lambda x: "yes" if "yes" in x.values else "no",
                "right_id": lambda x: "yes" if "yes" in x.values else "no",
                "tag": lambda x: np.sum(x == "yes"),
                "drone": lambda x: np.sum(x == "yes"),
                "prey": lambda x: np.sum(x == "yes"),
                "survey_start": ["min", "count"],
            }
        )
        .reset_index()
    )
    grouped.columns = [
        " ".join(col).strip() if isinstance(col, tuple) else col
        for col in grouped.columns
    ]

    column_renames = {
        "i3s_id": "I3S ID",
        "size <lambda>": "Size (mean)",
        "survey_start min": "First sighting",
        "survey_start count": "Total sightings",
        "sex <lambda>": "Sex (mode)",
        "scars <lambda>": "Identified scars",
        "left_id <lambda>": "Left ID",
        "right_id <lambda>": "Right ID",
        "tag <lambda>": "Tag count",
        "drone <lambda>": "Drone measurements",
        "prey <lambda>": "Prey samples",
    }
    grouped = grouped.rename(columns=column_renames)
    grouped["First sighting"] = grouped["First sighting"].dt.date

    return grouped


# Summary statistics
def get_summary_stats(df, frequency):
    # Add a constant column 'Year' with value 'All Years'

    df["First sighting"] = pd.to_datetime(df["First sighting"])

    if frequency == "All Time":
        df["Period"] = "All Years"
    elif frequency == "Yearly":
        df["Period"] = df["First sighting"].dt.to_period("Y")
    elif frequency == "Weekly":
        df["Period"] = df["First sighting"].dt.to_period("W")

    summary_stats = df.groupby("Period").agg(
        **{
            "Total sightings": ("Total sightings", np.sum),
            "Unique sightings": ("I3S ID", "count"),
            "Sightings per shark": ("Total sightings", np.mean),
            "Average size": ("Size (mean)", lambda x: x.mean()),
            "male_count": (
                "Sex (mode)",
                lambda x: (x == "male").sum(skipna=True),
            ),
            "female_count": (
                "Sex (mode)",
                lambda x: (x == "female").sum(skipna=True),
            ),
        }
    )

    summary_stats["Male % of total"] = 100 * (
        summary_stats.male_count
        / (summary_stats.female_count + summary_stats.male_count)
    )

    summary_stats.drop(columns=["male_count", "female_count"], inplace=True)

    return summary_stats

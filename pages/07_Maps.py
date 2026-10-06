import folium
import pandas as pd
import streamlit as st

from folium.plugins import HeatMap
from streamlit_folium import st_folium

from app.utils import (
    check_password,
    get_file_from_s3,
)


# ---------------------------------------------------------
# Page setup
# ---------------------------------------------------------

st.set_page_config(
    page_title="Spatial Analysis",
    page_icon="🗺️",
    layout="wide",
)

if not check_password():
    st.stop()

st.title("Spatial Distribution")

st.write(
    "Explore how the spatial distribution of whale shark sightings "
    "has changed through time."
)


# ---------------------------------------------------------
# Load data
# ---------------------------------------------------------

shark_sightings = get_file_from_s3(
    bucket_name="mada-whales-python",
    object_key="sharks/sightings.parquet",
)

df = shark_sightings.copy()


# ---------------------------------------------------------
# Clean dates
# ---------------------------------------------------------

df["survey_start"] = pd.to_datetime(
    df["survey_start"],
    errors="coerce",
    utc=True,
)


# ---------------------------------------------------------
# Extract coordinates
# ---------------------------------------------------------

# Use existing latitude/longitude columns if available.
# Otherwise extract them from the Kobo shark_geo field.

if "latitude" not in df.columns or "longitude" not in df.columns:

    if "shark_geo" not in df.columns:
        st.error("No shark geolocation field was found in the dataset.")
        st.stop()

    coords = (
        df["shark_geo"]
        .fillna("")
        .astype(str)
        .str.split()
    )

    df["latitude"] = pd.to_numeric(
        coords.str[0],
        errors="coerce",
    )

    df["longitude"] = pd.to_numeric(
        coords.str[1],
        errors="coerce",
    )

else:

    df["latitude"] = pd.to_numeric(
        df["latitude"],
        errors="coerce",
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"],
        errors="coerce",
    )


# ---------------------------------------------------------
# Remove invalid records
# ---------------------------------------------------------

df = df.dropna(
    subset=[
        "survey_start",
        "latitude",
        "longitude",
    ]
)

df = df[
    df["latitude"].between(-90, 90)
    & df["longitude"].between(-180, 180)
]

df["year"] = df["survey_start"].dt.year


if df.empty:
    st.warning("No sightings with valid coordinates are available.")
    st.stop()


# ---------------------------------------------------------
# Spatial filters
# ---------------------------------------------------------

available_years = sorted(
    df["year"].unique().tolist()
)

min_year = int(min(available_years))
max_year = int(max(available_years))

st.subheader("Explore Sightings")

control_1, control_2 = st.columns([2, 1])

with control_1:

    if min_year == max_year:

        year_range = (min_year, max_year)

        st.write(
            f"Year: **{min_year}**"
        )

    else:

        year_range = st.slider(
            "Year range",
            min_value=min_year,
            max_value=max_year,
            value=(min_year, max_year),
            step=1,
        )


with control_2:

    display_mode = st.selectbox(
        "Display",
        [
            "Heatmap",
            "Points",
            "Heatmap + Points",
        ],
    )


# ---------------------------------------------------------
# Apply year filter
# ---------------------------------------------------------

filtered_df = df[
    df["year"].between(
        year_range[0],
        year_range[1],
    )
].copy()


# ---------------------------------------------------------
# Sex filter
# ---------------------------------------------------------

if "sex" in filtered_df.columns:

    sex_values = sorted(
        filtered_df["sex"]
        .dropna()
        .astype(str)
        .unique()
        .tolist()
    )

    if sex_values:

        selected_sexes = st.multiselect(
            "Sex",
            options=sex_values,
            default=sex_values,
        )

        if selected_sexes:

            filtered_df = filtered_df[
                filtered_df["sex"]
                .astype(str)
                .isin(selected_sexes)
            ]

        else:

            filtered_df = filtered_df.iloc[0:0]


# ---------------------------------------------------------
# Map settings
# ---------------------------------------------------------

with st.expander("Map settings"):

    settings_1, settings_2 = st.columns(2)

    with settings_1:

        heat_radius = st.slider(
            "Heatmap radius",
            min_value=5,
            max_value=50,
            value=18,
            step=1,
        )

    with settings_2:

        point_radius = st.slider(
            "Point size",
            min_value=2,
            max_value=10,
            value=4,
            step=1,
        )


# ---------------------------------------------------------
# Summary
# ---------------------------------------------------------

summary_1, summary_2, summary_3 = st.columns(3)

summary_1.metric(
    "Sightings shown",
    f"{len(filtered_df):,}",
)


# Unique sharks if i3s_id exists in this dataset
if "i3s_id" in filtered_df.columns:

    unique_sharks = (
        filtered_df["i3s_id"]
        .dropna()
        .nunique()
    )

    summary_2.metric(
        "Unique sharks",
        f"{unique_sharks:,}",
    )

else:

    summary_2.metric(
        "Unique sharks",
        "—",
    )


summary_3.metric(
    "Years",
    filtered_df["year"].nunique(),
)


# ---------------------------------------------------------
# Stop if filters return nothing
# ---------------------------------------------------------

if filtered_df.empty:

    st.warning(
        "No sightings match the selected filters."
    )

    st.stop()


# ---------------------------------------------------------
# Map centre
# ---------------------------------------------------------

map_lat = filtered_df["latitude"].median()
map_lon = filtered_df["longitude"].median()


# ---------------------------------------------------------
# Create map
# ---------------------------------------------------------

m = folium.Map(
    location=[
        map_lat,
        map_lon,
    ],
    zoom_start=11,

    # Satellite is the default basemap
    tiles=(
        "https://server.arcgisonline.com/ArcGIS/rest/services/"
        "World_Imagery/MapServer/tile/{z}/{y}/{x}"
    ),

    attr="Esri World Imagery",
    control_scale=True,
)


# ---------------------------------------------------------
# Alternative street map
# ---------------------------------------------------------

folium.TileLayer(
    tiles="OpenStreetMap",
    name="Street map",
    overlay=False,
).add_to(m)


# ---------------------------------------------------------
# Heatmap
# ---------------------------------------------------------

if display_mode in [
    "Heatmap",
    "Heatmap + Points",
]:

    heat_points = (
        filtered_df[
            ["latitude", "longitude"]
        ]
        .values
        .tolist()
    )

    HeatMap(
        heat_points,
        name="Sighting density",
        radius=heat_radius,
        blur=15,
        min_opacity=0.25,
        max_zoom=13,
    ).add_to(m)


# ---------------------------------------------------------
# Individual sighting points
# ---------------------------------------------------------

if display_mode in [
    "Points",
    "Heatmap + Points",
]:

    point_layer = folium.FeatureGroup(
        name="Individual sightings"
    )

    for _, row in filtered_df.iterrows():

        date_text = row[
            "survey_start"
        ].strftime("%d %b %Y")

        popup_lines = [
            f"<b>Date:</b> {date_text}",
        ]


        # Shark ID
        if (
            "i3s_id" in row.index
            and pd.notna(row["i3s_id"])
        ):

            popup_lines.append(
                f"<b>Shark:</b> {row['i3s_id']}"
            )


        # Sighting ID
        if (
            "sighting_id" in row.index
            and pd.notna(row["sighting_id"])
        ):

            popup_lines.append(
                f"<b>Sighting ID:</b> "
                f"{row['sighting_id']}"
            )


        # Sex
        if (
            "sex" in row.index
            and pd.notna(row["sex"])
        ):

            popup_lines.append(
                f"<b>Sex:</b> {row['sex']}"
            )


        # Size
        if (
            "size" in row.index
            and pd.notna(row["size"])
        ):

            popup_lines.append(
                f"<b>Size:</b> {row['size']} m"
            )


        popup_html = "<br>".join(
            popup_lines
        )


        folium.CircleMarker(
            location=[
                row["latitude"],
                row["longitude"],
            ],
            radius=point_radius,
            popup=folium.Popup(
                popup_html,
                max_width=300,
            ),
            tooltip=date_text,
            fill=True,
            fill_opacity=0.75,
            weight=1,
        ).add_to(point_layer)


    point_layer.add_to(m)


# ---------------------------------------------------------
# Fit map to selected observations
# ---------------------------------------------------------

if len(filtered_df) > 1:

    south = filtered_df[
        "latitude"
    ].min()

    north = filtered_df[
        "latitude"
    ].max()

    west = filtered_df[
        "longitude"
    ].min()

    east = filtered_df[
        "longitude"
    ].max()


    m.fit_bounds(
        [
            [south, west],
            [north, east],
        ]
    )


# ---------------------------------------------------------
# Layer controls
# ---------------------------------------------------------

folium.LayerControl(
    collapsed=False,
).add_to(m)


# ---------------------------------------------------------
# Display map
# ---------------------------------------------------------

st_folium(
    m,
    use_container_width=True,
    height=750,
    key="spatial_map",
)


# ---------------------------------------------------------
# Context
# ---------------------------------------------------------

st.caption(
    "The heatmap represents the spatial density of recorded "
    "whale shark sightings, not estimated whale shark abundance. "
    "Differences in survey effort can affect apparent density."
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
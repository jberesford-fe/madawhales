import folium
import pandas as pd
import streamlit as st

from folium.plugins import HeatMapWithTime
from streamlit_folium import st_folium

from app.utils import (
    check_password,
    get_file_from_s3,
)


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
# Clean spatial data
# ---------------------------------------------------------

df["survey_start"] = pd.to_datetime(
    df["survey_start"],
    errors="coerce",
    utc=True,
)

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

df = df.dropna(
    subset=[
        "survey_start",
        "latitude",
        "longitude",
    ]
)

df["year"] = df["survey_start"].dt.year


# Remove impossible coordinates
df = df[
    df["latitude"].between(-90, 90)
    & df["longitude"].between(-180, 180)
]


if df.empty:
    st.warning("No sightings with valid coordinates are available.")
    st.stop()


# ---------------------------------------------------------
# Controls
# ---------------------------------------------------------

available_years = sorted(df["year"].unique().tolist())

st.subheader("Sighting Density Through Time")

st.caption(
    "Use the timeline on the map to explore how the distribution "
    "of recorded sightings changes between years."
)


# ---------------------------------------------------------
# Prepare yearly heatmap data
# ---------------------------------------------------------

heat_data = []
heat_years = []

for year in available_years:

    year_data = df[df["year"] == year]

    coordinates = year_data[
        ["latitude", "longitude"]
    ].values.tolist()

    if coordinates:
        heat_data.append(coordinates)
        heat_years.append(str(year))


# ---------------------------------------------------------
# Centre map on the observations
# ---------------------------------------------------------

map_lat = df["latitude"].median()
map_lon = df["longitude"].median()


# ---------------------------------------------------------
# Create map
# ---------------------------------------------------------
# ---------------------------------------------------------
# Create map
# ---------------------------------------------------------

m = folium.Map(
    location=[map_lat, map_lon],
    zoom_start=11,
    tiles=None,
    control_scale=True,
)

# Satellite basemap
folium.TileLayer(
    tiles=(
        "https://server.arcgisonline.com/ArcGIS/rest/services/"
        "World_Imagery/MapServer/tile/{z}/{y}/{x}"
    ),
    attr="Esri World Imagery",
    name="Satellite",
    overlay=False,
).add_to(m)

# Normal map as an alternative
folium.TileLayer(
    tiles="OpenStreetMap",
    name="Street map",
    overlay=False,
).add_to(m)


# ---------------------------------------------------------
# Static heatmap - all sightings
# ---------------------------------------------------------

from folium.plugins import HeatMap

heat_points = df[
    ["latitude", "longitude"]
].values.tolist()

HeatMap(
    heat_points,
    name="Sighting density",
    radius=18,
    blur=15,
    min_opacity=0.25,
    max_zoom=13,
).add_to(m)


# ---------------------------------------------------------
# Map controls
# ---------------------------------------------------------

folium.LayerControl().add_to(m)


# Fit map to sighting extent
m.fit_bounds(
    [
        [df["latitude"].min(), df["longitude"].min()],
        [df["latitude"].max(), df["longitude"].max()],
    ]
)


# ---------------------------------------------------------
# Display map
# ---------------------------------------------------------

st_folium(
    m,
    use_container_width=True,
    height=700,
)


# ---------------------------------------------------------
# Context
# ---------------------------------------------------------

st.caption(
    "Density represents recorded whale shark sightings, not estimated "
    "whale shark abundance. Areas surveyed more frequently may therefore "
    "show greater sighting density."
)

st.write(
    f"**{len(df):,} geolocated sightings** across "
    f"**{len(available_years)} years**."
)
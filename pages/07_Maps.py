import folium
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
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
    page_title="Spatial Distribution",
    page_icon="🗺️",
    layout="wide",
)

if not check_password():
    st.stop()

st.title("Spatial Distribution")

st.caption(
    "Explore the spatial distribution of whale shark sightings through time."
)


# ---------------------------------------------------------
# Load data
# ---------------------------------------------------------

shark_sightings = get_file_from_s3(
    bucket_name="mada-whales-python",
    object_key="sharks/sightings.parquet",
)

mapping_file = get_file_from_s3(
    bucket_name="mada-whales-python",
    object_key="files/mapping_testset.parquet",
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

if "latitude" not in df.columns or "longitude" not in df.columns:

    if "shark_geo" not in df.columns:
        st.error(
            "No shark geolocation field was found in the dataset."
        )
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
# Remove invalid spatial records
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
].copy()

df["year"] = (
    df["survey_start"]
    .dt.year
    .astype(int)
)

if df.empty:
    st.warning(
        "No sightings with valid coordinates are available."
    )
    st.stop()


# ---------------------------------------------------------
# Add I3S shark IDs
# ---------------------------------------------------------

id_mapping = mapping_file[
    [
        "sighting_id",
        "i3s_id",
    ]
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
# Check mapping integrity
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
        f"{len(mapping_conflicts)} sighting IDs are mapped to more "
        "than one I3S ID. These mappings need resolving before "
        "the spatial statistics can be calculated safely."
    )

    st.stop()


# One mapping per sighting
id_mapping = id_mapping.drop_duplicates(
    subset=["sighting_id"]
)

df = df.merge(
    id_mapping,
    on="sighting_id",
    how="left",
    validate="many_to_one",
)


# ---------------------------------------------------------
# Available years
# ---------------------------------------------------------

available_years = sorted(
    df["year"]
    .dropna()
    .unique()
    .tolist()
)

min_year = int(
    min(available_years)
)

max_year = int(
    max(available_years)
)


# ---------------------------------------------------------
# Viridis year colour scale
#
# Based on all available years so each year keeps the
# same colour when the filter changes.
# ---------------------------------------------------------

viridis = plt.get_cmap(
    "viridis"
)

if len(available_years) == 1:

    colour_positions = [
        0.5
    ]

else:

    colour_positions = [
        i / (len(available_years) - 1)
        for i in range(
            len(available_years)
        )
    ]

YEAR_COLOURS = {
    int(year): mcolors.to_hex(
        viridis(position)
    )
    for year, position in zip(
        available_years,
        colour_positions,
    )
}


# ---------------------------------------------------------
# Controls
# ---------------------------------------------------------

st.subheader(
    "Explore Sightings"
)

control_1, control_2 = st.columns(
    [2, 1]
)


with control_1:

    if min_year == max_year:

        year_range = (
            min_year,
            max_year,
        )

        st.write(
            f"**Year:** {min_year}"
        )

    else:

        year_range = st.slider(
            "Year range",
            min_value=min_year,
            max_value=max_year,
            value=(
                min_year,
                max_year,
            ),
            step=1,
        )


with control_2:

    display_mode = st.radio(
        "Map view",
        [
            "Density",
            "Sightings",
            "Both",
        ],
        horizontal=True,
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


if filtered_df.empty:

    st.warning(
        "No sightings match the selected year range."
    )

    st.stop()


# ---------------------------------------------------------
# Summary metrics
# ---------------------------------------------------------

sightings_shown = len(
    filtered_df
)

unique_sharks = (
    filtered_df["i3s_id"]
    .dropna()
    .nunique()
)


metric_1, metric_2, metric_3 = st.columns(
    3
)


metric_1.metric(
    "Sightings",
    f"{sightings_shown:,}",
)


metric_2.metric(
    "Identified sharks",
    f"{unique_sharks:,}",
)


if year_range[0] == year_range[1]:

    metric_3.metric(
        "Year",
        str(
            year_range[0]
        ),
    )

else:

    metric_3.metric(
        "Period",
        (
            f"{year_range[0]}"
            f"–"
            f"{year_range[1]}"
        ),
    )


# ---------------------------------------------------------
# Map centre
# ---------------------------------------------------------

map_lat = (
    filtered_df["latitude"]
    .median()
)

map_lon = (
    filtered_df["longitude"]
    .median()
)


# ---------------------------------------------------------
# Create satellite-only map
# ---------------------------------------------------------

m = folium.Map(
    location=[
        map_lat,
        map_lon,
    ],
    zoom_start=11,
    tiles=None,
    control_scale=True,
    zoom_control=True,
    prefer_canvas=True,
)


# ---------------------------------------------------------
# Satellite imagery
# ---------------------------------------------------------

folium.TileLayer(
    tiles=(
        "https://server.arcgisonline.com/"
        "ArcGIS/rest/services/"
        "World_Imagery/MapServer/"
        "tile/{z}/{y}/{x}"
    ),
    attr=(
        "Tiles © Esri — Source: Esri, Maxar, "
        "Earthstar Geographics, and the GIS User Community"
    ),
    name="Satellite",
    overlay=False,
    control=False,
    show=True,
).add_to(m)


# ---------------------------------------------------------
# Density layer
# ---------------------------------------------------------

if display_mode in [
    "Density",
    "Both",
]:

    heat_points = (
        filtered_df[
            [
                "latitude",
                "longitude",
            ]
        ]
        .values
        .tolist()
    )

    HeatMap(
        heat_points,
        radius=20,
        blur=16,
        min_opacity=0.25,
        max_zoom=14,
    ).add_to(m)


# ---------------------------------------------------------
# Individual sighting points
# ---------------------------------------------------------

if display_mode in [
    "Sightings",
    "Both",
]:

    for _, row in filtered_df.iterrows():

        year = int(
            row["year"]
        )

        point_colour = (
            YEAR_COLOURS[
                year
            ]
        )

        date_text = (
            row["survey_start"]
            .strftime(
                "%d %b %Y"
            )
        )


        # -------------------------------------------------
        # Hover tooltip
        # -------------------------------------------------

        tooltip_items = []


        # 1. Shark ID
        if pd.notna(
            row.get(
                "i3s_id"
            )
        ):

            tooltip_items.append(
                "<b>Shark:</b> "
                f"{row['i3s_id']}"
            )

        else:

            tooltip_items.append(
                "<b>Shark:</b> Unidentified"
            )


        # 2. Date
        tooltip_items.append(
            "<b>Date:</b> "
            f"{date_text}"
        )


        # 3. Year
        tooltip_items.append(
            "<b>Year:</b> "
            f"{year}"
        )


        # 4. Sex
        if (
            "sex" in row.index
            and pd.notna(
                row["sex"]
            )
        ):

            tooltip_items.append(
                "<b>Sex:</b> "
                f"{row['sex']}"
            )


        # 5. Size
        if (
            "size" in row.index
            and pd.notna(
                row["size"]
            )
        ):

            tooltip_items.append(
                "<b>Size:</b> "
                f"{row['size']} m"
            )


        # 6. Sighting ID
        if (
            "sighting_id" in row.index
            and pd.notna(
                row["sighting_id"]
            )
        ):

            tooltip_items.append(
                "<b>Sighting:</b> "
                f"{row['sighting_id']}"
            )


        tooltip_html = (
            "<div style='"
            "font-family:Arial,sans-serif;"
            "font-size:13px;"
            "line-height:1.6;"
            "min-width:210px;"
            "padding:2px 3px;"
            "'>"
            + "<br>".join(
                tooltip_items
            )
            + "</div>"
        )


        # -------------------------------------------------
        # Click popup
        # -------------------------------------------------

        popup_lines = [
            (
                "<div style='"
                "font-family:Arial,sans-serif;"
                "font-size:13px;"
                "line-height:1.55;"
                "min-width:180px;"
                "'>"
            ),
            (
                "<div style='"
                "font-size:16px;"
                "font-weight:700;"
                "margin-bottom:7px;"
                "'>"
                f"{date_text}"
                "</div>"
            ),
        ]


        if pd.notna(
            row.get(
                "i3s_id"
            )
        ):

            popup_lines.append(
                "<b>Shark ID</b>&nbsp;&nbsp;"
                f"{row['i3s_id']}"
                "<br>"
            )


        if (
            "sex" in row.index
            and pd.notna(
                row["sex"]
            )
        ):

            popup_lines.append(
                "<b>Sex</b>&nbsp;&nbsp;"
                f"{row['sex']}"
                "<br>"
            )


        if (
            "size" in row.index
            and pd.notna(
                row["size"]
            )
        ):

            popup_lines.append(
                "<b>Size</b>&nbsp;&nbsp;"
                f"{row['size']} m"
                "<br>"
            )


        popup_lines.append(
            "</div>"
        )

        popup_html = "".join(
            popup_lines
        )


        # -------------------------------------------------
        # Point
        # -------------------------------------------------

        folium.CircleMarker(
            location=[
                row["latitude"],
                row["longitude"],
            ],
            radius=5,
            color="#FFFFFF",
            weight=1.2,
            fill=True,
            fill_color=point_colour,
            fill_opacity=0.9,
            tooltip=folium.Tooltip(
                tooltip_html,
                sticky=True,
                direction="top",
                opacity=0.95,
            ),
            popup=folium.Popup(
                popup_html,
                max_width=280,
            ),
        ).add_to(m)


# ---------------------------------------------------------
# Year legend
# ---------------------------------------------------------

if display_mode in [
    "Sightings",
    "Both",
]:

    years_shown = sorted(
        filtered_df["year"]
        .astype(int)
        .unique()
        .tolist()
    )

    legend_rows = ""

    for year in years_shown:

        colour = (
            YEAR_COLOURS[
                year
            ]
        )

        legend_rows += f"""
        <div style="
            display:flex;
            align-items:center;
            margin-top:5px;
        ">
            <span style="
                display:inline-block;
                width:11px;
                height:11px;
                border-radius:50%;
                background:{colour};
                border:1px solid white;
                margin-right:8px;
            "></span>

            <span>
                {year}
            </span>
        </div>
        """

    legend_html = f"""
    <div style="
        position:fixed;
        bottom:28px;
        left:28px;
        z-index:9999;
        background:rgba(18,18,18,0.88);
        color:white;
        padding:11px 14px 12px 14px;
        border-radius:7px;
        font-family:Arial,sans-serif;
        font-size:12px;
        line-height:1.2;
        box-shadow:0 1px 4px rgba(0,0,0,0.35);
    ">

        <div style="
            font-weight:700;
            margin-bottom:3px;
            font-size:12px;
        ">
            Sighting year
        </div>

        {legend_rows}

    </div>
    """

    m.get_root().html.add_child(
        folium.Element(
            legend_html
        )
    )


# ---------------------------------------------------------
# Fit map to selected observations
# ---------------------------------------------------------

if len(filtered_df) > 1:

    south = (
        filtered_df["latitude"]
        .min()
    )

    north = (
        filtered_df["latitude"]
        .max()
    )

    west = (
        filtered_df["longitude"]
        .min()
    )

    east = (
        filtered_df["longitude"]
        .max()
    )

    m.fit_bounds(
        [
            [
                south,
                west,
            ],
            [
                north,
                east,
            ],
        ],
        padding=(
            20,
            20,
        ),
    )


# ---------------------------------------------------------
# Display map
# ---------------------------------------------------------

st_folium(
    m,
    use_container_width=True,
    height=760,
    key="spatial_map",
)


# ---------------------------------------------------------
# Method note
# ---------------------------------------------------------

if display_mode in [
    "Density",
    "Both",
]:

    st.caption(
        "Density represents the spatial concentration of recorded "
        "whale shark sightings. It is not an estimate of whale shark "
        "abundance and is not corrected for differences in survey effort."
    )

else:

    st.caption(
        "Each point represents a recorded whale shark sighting. "
        "Point colour indicates the year of the sighting."
    )
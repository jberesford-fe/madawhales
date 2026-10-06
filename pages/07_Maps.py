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

df["year"] = df["survey_start"].dt.year


if df.empty:
    st.warning("No sightings with valid coordinates are available.")
    st.stop()


# ---------------------------------------------------------
# Add I3S shark IDs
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


# Check for conflicting mappings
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
        "one I3S ID. These mappings need resolving before the spatial "
        "statistics can be calculated safely."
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
# Available years and colour palette
# ---------------------------------------------------------

available_years = sorted(
    df["year"]
    .dropna()
    .astype(int)
    .unique()
    .tolist()
)

min_year = min(available_years)
max_year = max(available_years)


YEAR_COLOURS = {
    2015: "#440154",
    2016: "#482878",
    2017: "#3E4989",
    2018: "#31688E",
    2019: "#26828E",
    2020: "#1F9E89",
    2021: "#35B779",
    2022: "#6DCD59",
    2023: "#B4DE2C",
    2024: "#FDE725",
    2025: "#F8961E",
    2026: "#F94144",
}


# Fallback colours in case later years appear
FALLBACK_COLOURS = [
    "#577590",
    "#43AA8B",
    "#90BE6D",
    "#F9C74F",
    "#F9844A",
    "#F94144",
]

for i, year in enumerate(available_years):

    if year not in YEAR_COLOURS:
        YEAR_COLOURS[year] = FALLBACK_COLOURS[
            i % len(FALLBACK_COLOURS)
        ]


# ---------------------------------------------------------
# Controls
# ---------------------------------------------------------

st.subheader("Explore Sightings")

control_1, control_2 = st.columns([2, 1])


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
            ].copy()

        else:

            filtered_df = filtered_df.iloc[0:0]


# ---------------------------------------------------------
# Stop if filters return nothing
# ---------------------------------------------------------

if filtered_df.empty:

    st.warning(
        "No sightings match the selected filters."
    )

    st.stop()


# ---------------------------------------------------------
# Summary metrics
# ---------------------------------------------------------

sightings_shown = len(filtered_df)

unique_sharks = (
    filtered_df["i3s_id"]
    .dropna()
    .nunique()
)

identified_sightings = (
    filtered_df["i3s_id"]
    .notna()
    .sum()
)


metric_1, metric_2, metric_3 = st.columns(3)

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
        str(year_range[0]),
    )

else:

    metric_3.metric(
        "Period",
        f"{year_range[0]}–{year_range[1]}",
    )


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

    legend_items = []

    for year in years_shown:

        colour = YEAR_COLOURS[
            year
        ]

        legend_items.append(
            f"""
            <span style="
                display:inline-flex;
                align-items:center;
                margin-right:20px;
                margin-bottom:6px;
                font-size:14px;
            ">
                <span style="
                    display:inline-block;
                    width:11px;
                    height:11px;
                    border-radius:50%;
                    background:{colour};
                    border:1px solid rgba(255,255,255,0.9);
                    margin-right:6px;
                "></span>
                {year}
            </span>
            """
        )

    st.markdown(
        """
        <div style="
            margin-top:4px;
            margin-bottom:8px;
        ">
        """
        + "".join(legend_items)
        + "</div>",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------
# Map centre
# ---------------------------------------------------------

map_lat = filtered_df[
    "latitude"
].median()

map_lon = filtered_df[
    "longitude"
].median()


# ---------------------------------------------------------
# Create SATELLITE-ONLY map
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
)


# Explicitly add satellite imagery as the ONLY basemap
folium.TileLayer(
    tiles=(
        "https://server.arcgisonline.com/ArcGIS/rest/services/"
        "World_Imagery/MapServer/tile/{z}/{y}/{x}"
    ),
    attr=(
        "Tiles © Esri — Source: Esri, Maxar, Earthstar "
        "Geographics, and the GIS User Community"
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

        point_colour = YEAR_COLOURS.get(
            year,
            "#FFFFFF",
        )

        date_text = (
            row["survey_start"]
            .strftime("%d %b %Y")
        )


        # ---------------------------------------------
        # Popup
        # ---------------------------------------------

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
                f"<div style='"
                f"font-size:16px;"
                f"font-weight:700;"
                f"margin-bottom:7px;"
                f"'>"
                f"{date_text}"
                f"</div>"
            ),
        ]


        # I3S ID
        if pd.notna(
            row.get("i3s_id")
        ):

            popup_lines.append(
                f"<b>Shark ID</b>&nbsp;&nbsp;"
                f"{row['i3s_id']}<br>"
            )


        # Sex
        if (
            "sex" in row.index
            and pd.notna(row["sex"])
        ):

            popup_lines.append(
                f"<b>Sex</b>&nbsp;&nbsp;"
                f"{row['sex']}<br>"
            )


        # Size
        if (
            "size" in row.index
            and pd.notna(row["size"])
        ):

            popup_lines.append(
                f"<b>Size</b>&nbsp;&nbsp;"
                f"{row['size']} m<br>"
            )


        # Sighting ID
        if (
            "sighting_id" in row.index
            and pd.notna(
                row["sighting_id"]
            )
        ):

            popup_lines.append(
                "<div style='"
                "margin-top:7px;"
                "font-size:10px;"
                "opacity:0.65;"
                "'>"
                f"{row['sighting_id']}"
                "</div>"
            )


        popup_lines.append(
            "</div>"
        )

        popup_html = "".join(
            popup_lines
        )


        # ---------------------------------------------
        # Point
        # ---------------------------------------------

        folium.CircleMarker(
            location=[
                row["latitude"],
                row["longitude"],
            ],
            radius=5,
            color="#FFFFFF",
            weight=1.25,
            fill=True,
            fill_color=point_colour,
            fill_opacity=0.9,
            tooltip=(
                f"{year} · {date_text}"
            ),
            popup=folium.Popup(
                popup_html,
                max_width=280,
            ),
        ).add_to(m)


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
        "Density shows the spatial concentration of recorded sightings. "
        "It does not represent estimated whale shark abundance and is "
        "not corrected for differences in survey effort."
    )

else:

    st.caption(
        "Points show individual recorded whale shark sightings. "
        "Point colour represents the year of the sighting."
    )
from pathlib import Path

import pandas as pd
import streamlit as st


DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
)
REQUIRED_COLUMNS = {
    "incident_id",
    "timestamp",
    "zone",
    "category",
    "severity_score",
    "lat",
    "lon",
    "status",
}


def parse_timestamp(value):
    if pd.isna(value):
        return pd.NaT

    value = str(value).strip()
    for date_format in DATE_FORMATS:
        timestamp = pd.to_datetime(value, format=date_format, errors="coerce")
        if not pd.isna(timestamp):
            return timestamp
    return pd.NaT


def clean_incidents(data):
    cleaned = data.copy()
    cleaned.columns = cleaned.columns.astype(str).str.strip()

    for column in ("zone", "category", "status"):
        cleaned[column] = (
            cleaned[column]
            .astype("string")
            .str.strip()
            .str.title()
            .replace("", pd.NA)
            .fillna("Unknown")
        )

    cleaned["timestamp_raw"] = cleaned["timestamp"]
    cleaned["timestamp"] = cleaned["timestamp"].map(parse_timestamp)
    cleaned["date_status"] = cleaned["timestamp"].notna().map(
        {True: "Valid", False: "Invalid date"}
    )

    for column in ("severity_score", "lat", "lon"):
        cleaned[column] = pd.to_numeric(cleaned[column], errors="coerce")

    return cleaned


st.set_page_config(page_title="Crime incidents", layout="wide")
st.title("Crime Incidents")

uploaded_file = st.sidebar.file_uploader(
    "Upload incidents CSV",
    type=["csv"],
    help="CSV must include incident_id, timestamp, zone, category, severity_score, lat, lon, and status.",
)

if uploaded_file is None:
    csv_source = Path(__file__).with_name("incidents.csv")
else:
    csv_source = uploaded_file

try:
    raw_incidents = pd.read_csv(csv_source)
except (FileNotFoundError, UnicodeDecodeError, pd.errors.ParserError) as error:
    st.error(f"Could not read the incidents CSV: {error}")
    st.stop()

raw_incidents.columns = raw_incidents.columns.astype(str).str.strip()
missing_columns = sorted(REQUIRED_COLUMNS.difference(raw_incidents.columns))
if missing_columns:
    st.error("CSV is missing required columns: " + ", ".join(missing_columns))
    st.stop()

incidents = clean_incidents(raw_incidents)

invalid_dates = incidents.loc[incidents["timestamp"].isna()]
missing_coordinates = incidents.loc[incidents[["lat", "lon"]].isna().any(axis=1)]
missing_severity = incidents["severity_score"].isna()
if missing_severity.any():
    st.warning(
        f"{int(missing_severity.sum())} incident(s) have an invalid or missing "
        "severity score; they are excluded from severity filtering."
    )

st.sidebar.header("Filters")
zones = sorted(incidents["zone"].unique().tolist())
statuses = sorted(incidents["status"].unique().tolist())
selected_zones = st.sidebar.multiselect("Zone", zones, default=zones)
selected_statuses = st.sidebar.multiselect("Status", statuses, default=statuses)

valid_severity = incidents["severity_score"].dropna()
if valid_severity.empty:
    st.error("CSV must contain at least one valid severity_score.")
    st.stop()
minimum_severity = float(valid_severity.min())
maximum_severity = float(valid_severity.max())
if minimum_severity < maximum_severity:
    severity_filter = st.sidebar.slider(
        "Minimum severity score",
        min_value=minimum_severity,
        max_value=maximum_severity,
        value=minimum_severity,
    )
else:
    severity_filter = minimum_severity
    st.sidebar.caption(f"Minimum severity score: {minimum_severity:g}")

filtered_incidents = incidents.loc[
    incidents["zone"].isin(selected_zones)
    & incidents["status"].isin(selected_statuses)
    & incidents["severity_score"].ge(severity_filter)
]

st.subheader("Priority queue: zones needing patrol")
st.caption(
    "Ranks all Open/Pending incidents in the uploaded CSV, independently of "
    "the sidebar filters."
)
active_incidents = incidents.loc[
    incidents["status"].isin(["Open", "Pending"])
].copy()
active_incidents["late_night"] = (
    active_incidents["timestamp"].dt.hour.between(0, 4).fillna(False)
)
priority_queue = (
    active_incidents.groupby("zone", as_index=False)
    .agg(
        active_incidents=("incident_id", "count"),
        severity_total=("severity_score", "sum"),
        late_night_count=("late_night", "sum"),
    )
)
priority_queue["risk_score"] = (
    priority_queue["severity_total"] + priority_queue["late_night_count"] * 2
)
priority_queue = priority_queue.sort_values(
    ["risk_score", "active_incidents", "zone"],
    ascending=[False, False, True],
).head(5)

if priority_queue.empty:
    st.info("There are no Open or Pending incidents to prioritize.")
else:
    st.dataframe(
        priority_queue[
            [
                "zone",
                "risk_score",
                "severity_total",
                "late_night_count",
                "active_incidents",
            ]
        ],
        hide_index=True,
        use_container_width=True,
    )

st.subheader("Incidents by category")
category_counts = (
    filtered_incidents["category"]
    .value_counts()
    .rename_axis("category")
    .reset_index(name="incident_count")
)
if category_counts.empty:
    st.info("No incidents match the selected filters.")
else:
    st.bar_chart(category_counts.set_index("category"))

st.subheader("Incident locations")
map_data = filtered_incidents.loc[
    filtered_incidents[["lat", "lon"]].notna().all(axis=1), ["lat", "lon"]
]
if map_data.empty:
    st.info("No incidents with valid latitude and longitude match the filters.")
else:
    st.map(map_data)
if not missing_coordinates.empty:
    st.caption(
        f"{len(missing_coordinates)} incident(s) with missing coordinates "
        "are excluded from the map."
    )

st.subheader("Filtered incident data")
display_columns = [
    "incident_id",
    "timestamp",
    "zone",
    "category",
    "severity_score",
    "lat",
    "lon",
    "status",
    "date_status",
]
st.dataframe(
    filtered_incidents[display_columns],
    hide_index=True,
    use_container_width=True,
)

if not invalid_dates.empty:
    st.warning("These incidents have an unrecognized or missing date.")
    st.dataframe(
        invalid_dates[["incident_id", "timestamp_raw"]],
        hide_index=True,
        use_container_width=True,
    )

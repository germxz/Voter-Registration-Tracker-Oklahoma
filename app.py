from pathlib import Path

import pandas as pd
import streamlit as st


# Data source and expected CSV columns
DATA_FILE = Path(__file__).with_name("voter_registration.csv")
PARTIES = ["republican", "democrat", "independent", "libertarian"]
PARTY_LABELS = {
    "republican": "Republican",
    "democrat": "Democrat",
    "independent": "Independent",
    "libertarian": "Libertarian",
}
REQUIRED_COLUMNS = {"month", "county", "total", *PARTIES}


# Configure the dashboard page and visual style
st.set_page_config(
    page_title="Oklahoma Voter Registration",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    :root {
        --ink: #202a32;
        --muted: #65727a;
        --line: #dce3e2;
        --paper: #f4f7f5;
        --red: #bd4a43;
        --blue: #3c6f9f;
        --green: #21806e;
        --gold: #c1842e;
    }
    .stApp { background: var(--paper); color: var(--ink); }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stSidebar"] { background: #eaf0ed; }
    [data-testid="stMetric"] {
        background: #fff;
        border: 1px solid var(--line);
        border-top: 3px solid var(--green);
        border-radius: 4px;
        padding: 14px 16px;
    }
    [data-testid="stMetricLabel"] { color: var(--muted); }
    h1, h2, h3 { color: var(--ink); font-family: Georgia, serif; }
    .eyebrow {
        color: var(--green);
        font-size: 0.74rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin-bottom: 0.15rem;
    }
    .report-note { color: var(--muted); font-size: 0.92rem; }
    </style>
    """,
    unsafe_allow_html=True,
)


# Load the CSV, validate its columns, and normalize its values
@st.cache_data
def load_data(path: str, modified_at: float) -> pd.DataFrame:
    data = pd.read_csv(path)
    missing = REQUIRED_COLUMNS.difference(data.columns)
    if missing:
        raise ValueError(f"CSV is missing required columns: {', '.join(sorted(missing))}")

    data["month"] = pd.to_datetime(data["month"], errors="coerce")
    data["county"] = data["county"].astype("string").str.strip().str.upper()
    for column in [*PARTIES, "total"]:
        data[column] = pd.to_numeric(data[column], errors="coerce")
    return data.dropna(subset=["month", "county", *PARTIES, "total"])


# Show the title and handle missing or invalid data
st.markdown('<div class="eyebrow">Oklahoma · 2026</div>', unsafe_allow_html=True)
st.title("Voter registration")

if not DATA_FILE.exists():
    st.error("The data file voter_registration.csv is missing. Run pull_records.py first.")
    st.stop()

try:
    df = load_data(str(DATA_FILE), DATA_FILE.stat().st_mtime)
except (OSError, ValueError, pd.errors.ParserError) as error:
    st.error(f"Could not load voter_registration.csv: {error}")
    st.stop()

if df.empty:
    st.error("No valid voter registration records were found in the CSV.")
    st.stop()

# Build the available month and county choices
available_months = sorted(df["month"].unique())
month_labels = [pd.Timestamp(month).strftime("%Y-%m-%d") for month in available_months]
county_names = sorted(df["county"].dropna().unique())

# Collect the user's reporting-period and county filters
with st.sidebar:
    st.header("Filters")
    start_label, end_label = st.select_slider(
        "Reporting period",
        options=month_labels,
        value=(month_labels[0], month_labels[-1]),
        format_func=lambda value: pd.Timestamp(value).strftime("%b %Y"),
    )
    selected_counties = st.multiselect(
        "Counties",
        options=county_names,
        placeholder="All counties",
        help="Leave empty to view statewide totals.",
    )
    st.caption(f"Source file: {DATA_FILE.name}")

# Apply filters and calculate monthly and latest-snapshot totals
start_month = pd.Timestamp(start_label)
end_month = pd.Timestamp(end_label)
geography = df if not selected_counties else df[df["county"].isin(selected_counties)]
period = geography[geography["month"].between(start_month, end_month)]
if period.empty:
    st.warning("There are no records for the selected filters.")
    st.stop()

monthly = (
    period.groupby("month", as_index=False)[[*PARTIES, "total"]]
    .sum()
    .sort_values("month")
)
latest_month = monthly["month"].iloc[-1]
latest_total = int(monthly["total"].iloc[-1])

comparison_months = sorted(geography.loc[geography["month"] < latest_month, "month"].unique())
if comparison_months:
    previous_month = comparison_months[-1]
    previous_total = int(geography.loc[geography["month"] == previous_month, "total"].sum())
    delta = latest_total - previous_total
    delta_percent = delta / previous_total * 100 if previous_total else 0
    total_delta = f"{delta:+,} ({delta_percent:+.2f}%) vs {previous_month:%b}"
else:
    total_delta = None

latest_counties = geography[geography["month"] == latest_month]
county_count = latest_counties["county"].nunique()
monthly_change = monthly["total"].iloc[-1] - monthly["total"].iloc[-2] if len(monthly) > 1 else None


# Display summary metrics for the selected geography and period
st.markdown(
    f'<p class="report-note">Latest snapshot: {latest_month:%B} {latest_month.day}, {latest_month.year} '
    f'· {"Statewide" if not selected_counties else ", ".join(selected_counties)}</p>',
    unsafe_allow_html=True,
)

metric_columns = st.columns(4)
metric_columns[0].metric("Registered voters", f"{latest_total:,}", total_delta)
metric_columns[1].metric(
    "Monthly change",
    f"{int(monthly_change):+,}" if monthly_change is not None else "—",
    help="Change from the prior month in the selected reporting period.",
)
metric_columns[2].metric("Counties included", f"{county_count:,}")
metric_columns[3].metric("Snapshots", f"{len(monthly):,}")


# Chart monthly party trends and the latest party totals
st.divider()
trend_column, mix_column = st.columns([1.7, 1], gap="large")

with trend_column:
    st.subheader("Registration by party")
    st.caption("Monthly registered-voter counts for the selected geography.")
    trend = monthly.set_index("month")[PARTIES].rename(columns=PARTY_LABELS)
    st.line_chart(
        trend,
        height=340,
        color=["#bd4a43", "#3c6f9f", "#21806e", "#c1842e"],
        y_label="Registered voters",
    )

with mix_column:
    st.subheader("Latest party totals")
    st.caption(f"{latest_month:%B %Y}")
    latest_party = latest_counties[PARTIES].sum().rename(index=PARTY_LABELS)
    party_chart = latest_party.rename_axis("Party").to_frame("Registrations")
    st.bar_chart(
        party_chart,
        horizontal=True,
        height=340,
        color="#21806e",
        x_label="Registrations",
    )


# Show which party grew fastest over the selected months
st.divider()
st.subheader("Which party grew fastest? (Reporting period)")

first = monthly[PARTIES].iloc[0]    # counts in the first month
last = monthly[PARTIES].iloc[-1]    # counts in the last month

growth = (last - first) / first * 100    # percent change for each party
growth = growth.rename(index=PARTY_LABELS)    # nicer names

st.bar_chart(growth.rename("% change"), horizontal=True)


# Show how many voters each party gained or lost each month
st.subheader("Monthly gains and losses")

changes = monthly.set_index("month")[PARTIES].diff().dropna()    # this month minus last month
changes.index = changes.index.strftime("%Y-%m")    # short month labels
changes = changes.rename(columns=PARTY_LABELS)

st.bar_chart(
    changes,
    stack=False,    # bars side by side
    color=["#bd4a43", "#3c6f9f", "#21806e", "#c1842e"],    # same colors as your line chart
    y_label="Voters gained or lost",
)

# Show county rankings and the latest county-level details
st.divider()
ranking_column, table_column = st.columns([1, 1.4], gap="large")
with ranking_column:
    st.subheader("County ranking")
    st.caption(f"Top counties by total registration · {latest_month:%B %Y}")
    ranking = latest_counties.nlargest(12, "total").sort_values("total")
    st.bar_chart(
        ranking.set_index("county")[["total"]],
        horizontal=True,
        height=420,
        color="#3c6f9f",
        x_label="Registered voters",
    )

with table_column:
    st.subheader("County detail")
    st.caption("Latest available counts for counties in the current selection.")
    detail = latest_counties.sort_values("total", ascending=False)[
        ["county", *PARTIES, "total"]
    ].rename(columns={"county": "County", **PARTY_LABELS, "total": "Total"})
    st.dataframe(
        detail,
        hide_index=True,
        width="stretch",
        height=420,
        column_config={
            column: st.column_config.NumberColumn(format="%d")
            for column in [*PARTY_LABELS.values(), "Total"]
        },
    )

# Let the user download the filtered records
st.download_button(
    "Download filtered data",
    data=period.to_csv(index=False).encode("utf-8"),
    file_name="voter_registration_filtered.csv",
    mime="text/csv",
)
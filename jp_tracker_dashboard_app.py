
import streamlit as st
import pandas as pd
import numpy as np
from datetime import date, timedelta
import io

from tracker_parser import load_all_sheets, build_daily_model

st.set_page_config(page_title="Japanese Learning Dashboard", layout="wide")

st.title("📚 Japanese Learning Dashboard")
st.write("Track your daily study, listening, reading, sentences, words, XP/levels, and more — across all six sheets.")

with st.sidebar:
    st.header("Load your tracker")
    uploaded = st.file_uploader("Upload your Excel tracker (.xlsx)", type=["xlsx"])
    default_path = st.text_input("...or use a local path", value="Copy of 日本語 V.3.0 Data Tracker.xlsx")
    st.caption("If both are provided, uploaded file takes precedence.")

    st.markdown("---")
    st.header("Filters")
    # Date range filters will be initialized after loading data

# Load workbook
xls = None
try:
    if uploaded is not None:
        xls = pd.ExcelFile(uploaded)
    else:
        # Try default path if exists
        import os
        if os.path.exists(default_path):
            xls = pd.ExcelFile(default_path)
except Exception as e:
    st.error(f"Could not open Excel file: {e}")

if xls is None:
    st.info("Upload your tracker or provide a valid path to begin.")
    st.stop()

# Parse & build model
raw_sheets = load_all_sheets(xls)
daily, artifacts = build_daily_model(raw_sheets)

if daily.empty:
    st.warning("No daily data could be derived. Check that your sheets contain 'Date' rows and expected columns.")
    st.stop()

# Sidebar filters (date range)
min_date = daily["date"].min()
max_date = daily["date"].max()
start, end = st.sidebar.date_input("Date range", [min_date, max_date], min_value=min_date, max_value=max_date)
if isinstance(start, list) or isinstance(start, tuple):
    start, end = start  # streamlit quirk

# Filtered view
mask = (daily["date"] >= start) & (daily["date"] <= end)
df = daily.loc[mask].copy()

# ---- KPIs ----
c1, c2, c3, c4, c5 = st.columns(5)
total_hours = df.get("total_hours_combined", pd.Series([0])).sum()
reading_hours = df.get("reading_hours", pd.Series([0])).sum() + df.get("reading_volume_hours", pd.Series([0])).sum() + df.get("reading_log_hours", pd.Series([0])).sum()
listening_hours = df.get("listening_hours", pd.Series([0])).sum()
immersion_hours = df.get("immersion_hours", pd.Series([0])).sum()
anki_hours = df.get("anki_hours", pd.Series([0])).sum()

c1.metric("Total Hours", f"{total_hours:.1f}")
c2.metric("Reading Hours", f"{reading_hours:.1f}")
c3.metric("Listening Hours", f"{listening_hours:.1f}")
c4.metric("Immersion Hours", f"{immersion_hours:.1f}")
c5.metric("Anki Hours", f"{anki_hours:.1f}")

c6, c7, c8 = st.columns(3)
sentences_added = int(df.get("sentences_added", pd.Series([0])).sum())
words_added = int(df.get("words_added", pd.Series([0])).sum())
pages_read = int(df.get("pages_read", pd.Series([0])).sum())

c6.metric("Sentences Added", f"{sentences_added}")
c7.metric("Words Added", f"{words_added}")
c8.metric("Pages Read", f"{pages_read}")

st.markdown("---")

# ---- Charts ----
st.subheader("Daily Hours")
st.line_chart(df.set_index("date")[
    [c for c in ["reading_hours","listening_hours","immersion_hours","anki_hours","reading_volume_hours","reading_log_hours"]
     if c in df.columns]
])

st.subheader("Daily Counts")
st.bar_chart(df.set_index("date")[
    [c for c in ["sentences_added","words_added","pages_read","unknown_words","words_marked_known"]
     if c in df.columns]
])

# ---- Tables ----
st.subheader("Daily Detail")
st.dataframe(df.set_index("date"))

# EXP/Levels (if available)
exp_series = artifacts.get("exp_series")
if exp_series is not None and not exp_series.empty:
    st.subheader("XP / Level Progress")
    st.line_chart(exp_series.set_index("date")[
        [c for c in ["xp","level"] if c in exp_series.columns]
    ])

# Snapshot maps / current stats
st.markdown("---")
colA, colB = st.columns(2)
with colA:
    st.subheader("Current Stats (from sheet)")
    st.json(artifacts.get("current_stats", {}))
with colB:
    st.subheader("Snapshot (rollups)")
    st.json(artifacts.get("snapshot_map", {}))

# ---- Export ----
st.markdown("---")
st.subheader("Export filtered data")
csv_bytes = df.to_csv(index=False).encode("utf-8")
st.download_button("Download CSV (filtered)", data=csv_bytes, file_name="jp_learning_daily_filtered.csv", mime="text/csv")

st.caption("Tip: Keep logging in your spreadsheet as usual. Re-run this dashboard to see updated insights.")

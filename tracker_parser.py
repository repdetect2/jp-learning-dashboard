
import pandas as pd
import numpy as np
from datetime import datetime, date, time, timedelta

# ---------- Utilities ----------

def _excel_time_to_hours(val):
    """
    Convert Excel-stored time values to hours as float.
    Accepts: datetime.time, pandas Timedelta, strings like '0:21', numeric Excel fractions.
    """
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return 0.0

    # Timedelta already
    if isinstance(val, pd.Timedelta):
        return val.total_seconds() / 3600.0

    # datetime.time
    if isinstance(val, time):
        return (val.hour * 3600 + val.minute * 60 + val.second) / 3600.0

    # pandas Timestamp (time only is rare)
    if isinstance(val, pd.Timestamp):
        # If it's a date-time, attempt to use time component
        return (val.hour * 3600 + val.minute * 60 + val.second) / 3600.0

    # Numeric fraction (Excel time: 1.0 = 24 hours)
    if isinstance(val, (int, float)) and not np.isnan(val):
        # Heuristic: if value <= 1.5, assume Excel day fraction
        if 0 <= val <= 1.5:
            return float(val) * 24.0
        # Otherwise treat as hours already
        return float(val)

    # Strings: 'HH:MM' or 'H:MM:SS' or 'MM:SS'
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return 0.0
        parts = s.split(":")
        try:
            if len(parts) == 2:
                h = int(parts[0]); m = int(parts[1]); sec = 0
            elif len(parts) == 3:
                h = int(parts[0]); m = int(parts[1]); sec = int(parts[2])
            else:
                return float(s)
            return (h * 3600 + m * 60 + sec) / 3600.0
        except Exception:
            try:
                return float(s)
            except Exception:
                return 0.0

    return 0.0

def _promote_first_row_to_header(df: pd.DataFrame) -> pd.DataFrame:
    """If the first row looks like header labels (contains 'Date' or many strings),
    make it the header. Otherwise, return df as is."""
    if df.empty:
        return df
    first_row = df.iloc[0]
    row_strs = sum(isinstance(x, str) for x in first_row)
    if any(str(x).strip().lower() == "date" for x in first_row) or row_strs >= max(3, int(0.6 * len(first_row))):
        new_cols = [str(c) if not (isinstance(c, float) and np.isnan(c)) else "" for c in first_row]
        new_df = df[1:].copy()
        new_df.columns = new_cols
        return new_df
    return df

def _find_date_column(df: pd.DataFrame):
    """Return name of a likely date column, else None."""
    for c in df.columns:
        lc = str(c).strip().lower()
        if "date" in lc:
            return c
    for c in df.columns:
        try:
            parsed = pd.to_datetime(df[c], errors="coerce")
            if parsed.notna().sum() >= max(5, int(0.2 * len(df))):
                return c
        except Exception:
            pass
    return None

# ---------- Sheet parsers ----------

def parse_stats_sheet(df_raw: pd.DataFrame):
    """
    Stats sheet: daily tracker with RD (Reading), LI (Listening), IM (Immersion), Anki, ST Added, Words Added, etc.
    We try to create a tidy daily dataframe with hours and counts.
    """
    df = _promote_first_row_to_header(df_raw)
    df = df.rename(columns={c: str(c).strip() for c in df.columns})

    date_col = _find_date_column(df)
    if not date_col:
        return pd.DataFrame()

    key_map = {
        "reading_hours": ["RD", "Reading", "Read Time", "Reading Time"],
        "listening_hours": ["LI", "Listening", "Listen Time", "Listening Time", "Passive LI", "Active LI"],
        "immersion_hours": ["IM", "Immersion"],
        "anki_hours": ["Anki"],
        "sentences_added": ["ST Added", "Sentences Added", "ST's"],
        "words_added": ["Words Added", "Amount of Words"]
    }

    out = pd.DataFrame()
    out["date"] = pd.to_datetime(df[date_col], errors="coerce").dt.date

    def gather_hours(keys):
        total = np.zeros(len(df), dtype=float)
        for k in keys:
            if k in df.columns:
                total += df[k].apply(_excel_time_to_hours).values
        return total

    def gather_counts(keys):
        total = np.zeros(len(df), dtype=float)
        for k in keys:
            if k in df.columns:
                series = pd.to_numeric(df[k], errors="coerce").fillna(0.0).values
                total += series
        return total

    out["reading_hours"]   = gather_hours(key_map["reading_hours"])
    out["listening_hours"] = gather_hours(key_map["listening_hours"])
    out["immersion_hours"] = gather_hours(key_map["immersion_hours"])
    out["anki_hours"]      = gather_hours(key_map["anki_hours"])
    out["sentences_added"] = gather_counts(key_map["sentences_added"])
    out["words_added"]     = gather_counts(key_map["words_added"])

    out = out[out["date"].notna()]
    out = out.groupby("date", as_index=False).sum(numeric_only=True)

    out["total_hours"] = out[["reading_hours","listening_hours","immersion_hours","anki_hours"]].sum(axis=1)
    return out

def parse_reading_volume(df_raw: pd.DataFrame):
    """
    Reading Volume: session-based timing (R1,R2,R3 and T1,T2,T3), letters read/day, speed.
    We'll try to unify to daily totals/hours + speed estimates.
    """
    df = _promote_first_row_to_header(df_raw)
    df = df.rename(columns={c: str(c).strip() for c in df.columns})
    date_col = _find_date_column(df)
    if not date_col:
        return pd.DataFrame()

    run_cols = [c for c in df.columns if str(c).strip().upper() in {"R1","R2","R3","T1","T2","T3"}]
    letters_cols = [c for c in df.columns if "letters" in str(c).lower()]

    out = pd.DataFrame()
    out["date"] = pd.to_datetime(df[date_col], errors="coerce").dt.date

    if run_cols:
        hours = df[run_cols].applymap(_excel_time_to_hours).sum(axis=1)
    else:
        hours = 0.0
    out["reading_volume_hours"] = hours

    if letters_cols:
        out["letters_read"] = df[letters_cols].apply(pd.to_numeric, errors="coerce").sum(axis=1)
    else:
        out["letters_read"] = 0.0

    out = out.groupby("date", as_index=False).sum(numeric_only=True)
    return out

def parse_reading_log(df_raw: pd.DataFrame):
    """
    Reading Log: per-book sessions with time and pages, unknown words, etc.
    We'll normalize to daily totals for hours and pages, and efficiency metrics.
    """
    df = _promote_first_row_to_header(df_raw).rename(columns=lambda c: str(c).strip())
    date_col = _find_date_column(df)
    if not date_col:
        return pd.DataFrame()

    time_cols = [c for c in df.columns if "time" in c.lower()]
    pages_cols = [c for c in df.columns if "page" in c.lower()]
    unknown_cols = [c for c in df.columns if "unknown" in c.lower()]
    known_cols = [c for c in df.columns if "known" in c.lower()]

    out = pd.DataFrame()
    out["date"] = pd.to_datetime(df[date_col], errors="coerce").dt.date
    out["reading_log_hours"] = df[time_cols].applymap(_excel_time_to_hours).sum(axis=1) if time_cols else 0.0
    out["pages_read"] = df[pages_cols].apply(pd.to_numeric, errors="coerce").sum(axis=1) if pages_cols else 0.0
    out["unknown_words"] = df[unknown_cols].apply(pd.to_numeric, errors="coerce").sum(axis=1) if unknown_cols else 0.0
    out["words_marked_known"] = df[known_cols].apply(pd.to_numeric, errors="coerce").sum(axis=1) if known_cols else 0.0

    out = out.groupby("date", as_index=False).sum(numeric_only=True)
    return out

def parse_exp_bar(df_raw: pd.DataFrame):
    """
    EXP Bar: many columns, but we try to extract level and XP totals by date if present.
    Otherwise we will just compute cumulative XP if columns look like XP deltas.
    """
    df = _promote_first_row_to_header(df_raw).rename(columns=lambda c: str(c).strip())
    date_col = _find_date_column(df)
    if not date_col:
        return pd.DataFrame(), {}

    level_cols = [c for c in df.columns if "level" in c.lower()]
    xp_cols = [c for c in df.columns if "xp" in c.lower() or "exp" in c.lower()]

    series = pd.DataFrame()
    series["date"] = pd.to_datetime(df[date_col], errors="coerce").dt.date
    if xp_cols:
        series["xp"] = df[xp_cols].apply(pd.to_numeric, errors="coerce").sum(axis=1)
    if level_cols:
        series["level"] = df[level_cols].apply(pd.to_numeric, errors="coerce").max(axis=1)
    series = series.groupby("date", as_index=False).sum(numeric_only=True)

    current = {}
    for col in ["level", "xp"]:
        if col in series.columns and series[col].notna().any():
            current[col] = float(series[col].iloc[-1])
    return series, current

def parse_current_stats(df_raw: pd.DataFrame):
    """
    Current Stats: key/value-like dashboard. We'll try to read first two rows/cols
    treating first column as keys and second as values.
    """
    df = _promote_first_row_to_header(df_raw)
    narrow = {}
    try:
        key_col = df.columns[0]
        val_col = df.columns[1] if len(df.columns) > 1 else None
        if val_col is not None:
            for _, row in df.iterrows():
                k = str(row[key_col]).strip()
                v = row[val_col]
                if k and k.lower() != "nan":
                    narrow[k] = v
    except Exception:
        pass
    return narrow

def parse_snapshot(df_raw: pd.DataFrame):
    """
    Snapshot: totals and spans; try to extract a few well-known labels from first col -> second col.
    """
    df = _promote_first_row_to_header(df_raw)
    mapping = {}
    try:
        c0 = df.columns[0]; c1 = df.columns[1] if len(df.columns) > 1 else None
        if c1 is not None:
            for _, row in df.iterrows():
                k = str(row[c0]).strip()
                v = row[c1]
                if k and k.lower() != "nan":
                    mapping[k] = v
    except Exception:
        pass
    return mapping

def load_all_sheets(xls: pd.ExcelFile):
    names = xls.sheet_names
    wanted = {"Stats","Reading Volume","Reading Log","EXP Bar","Current Stats","Snapshot"}
    found = {n for n in names if n in wanted}

    results = {}
    for n in found:
        df = xls.parse(n, header=None)  # read raw, we'll promote headers manually
        results[n] = df
    return results

def build_daily_model(sheets: dict):
    """
    Build a combined daily time series from parsed sheets.
    Returns:
      daily_df: date-indexed totals across activities
      artifacts: dict of helpful side data (exp_series, current_stats, snapshot_map, per-sheet dfs)
    """
    stats_df = parse_stats_sheet(sheets.get("Stats", pd.DataFrame()))
    rv_df = parse_reading_volume(sheets.get("Reading Volume", pd.DataFrame()))
    rl_df = parse_reading_log(sheets.get("Reading Log", pd.DataFrame()))
    exp_series, exp_current = parse_exp_bar(sheets.get("EXP Bar", pd.DataFrame()))
    current_stats = parse_current_stats(sheets.get("Current Stats", pd.DataFrame()))
    snapshot_map = parse_snapshot(sheets.get("Snapshot", pd.DataFrame()))

    daily = None
    for d in [stats_df, rv_df, rl_df]:
        if d is not None and not d.empty:
            daily = d if daily is None else pd.merge(daily, d, on="date", how="outer")

    if daily is None:
        daily = pd.DataFrame(columns=["date"])

    for col in daily.columns:
        if col != "date":
            daily[col] = pd.to_numeric(daily[col], errors="coerce").fillna(0.0)

    daily = daily.sort_values("date")
    cand_hours = [c for c in daily.columns if c.endswith("_hours")]
    if cand_hours:
        daily["total_hours_combined"] = daily[cand_hours].sum(axis=1)

    artifacts = {
        "exp_series": exp_series,
        "exp_current": exp_current,
        "current_stats": current_stats,
        "snapshot_map": snapshot_map,
        "stats_df": stats_df,
        "reading_volume_df": rv_df,
        "reading_log_df": rl_df
    }
    return daily, artifacts

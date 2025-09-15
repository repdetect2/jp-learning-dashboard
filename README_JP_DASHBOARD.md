
# Japanese Learning Dashboard

An interactive dashboard that reads your six-sheet tracker Excel and shows daily/weekly totals, KPIs, and charts.

## Files
- `jp_tracker_dashboard_app.py` — Streamlit app
- `tracker_parser.py` — parsing utilities for all six sheets
- `requirements.txt` — Python dependencies

## How to run
1. Create a virtual environment (recommended).
2. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```
3. Put your Excel workbook in the same folder as the app, or upload it via the app UI.
4. Launch the app:
   ```bash
   streamlit run jp_tracker_dashboard_app.py
   ```
5. In the sidebar, either upload your `.xlsx` file or set the local path (defaults to `Copy of 日本語 V.3.0 Data Tracker.xlsx`).

## Notes
- The parser is resilient to sheets where the first row contains the real header (common in this workbook).
- Time values (e.g., `0:21`) are normalized into hours automatically.
- The dashboard shows:
  - KPIs for total hours, reading, listening, immersion, anki
  - Totals for sentences and words added
  - Daily charts for hours and counts
  - XP/level trend (if present)
  - Current Stats and Snapshot as JSON (for quick reference)
- You can export the filtered daily dataset as a CSV from the UI.

## Extending
- If your column naming changes, update `tracker_parser.py` key maps or add synonyms.
- To add goals/alerts, compute goal deltas and show colored indicators in the UI.

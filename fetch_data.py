"""
Daily Institutional F&O Data Dashboard — Data Fetcher & Report Generator

Fetches participant-wise open interest data from NSE archives,
computes derived metrics, and generates a styled HTML dashboard.
"""

import os
import io
import sys
import requests
import pandas as pd
from datetime import datetime, timedelta
from jinja2 import Environment, FileSystemLoader
from collections import OrderedDict
from fetch_buildup import fetch_all_buildup, save_buildup_csv

# ─── Configuration ───────────────────────────────────────────────────────────

BASE_URL = "https://archives.nseindia.com/content/nsccl/fao_participant_oi_{}.csv"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/csv,text/plain,*/*",
}

# Number of historical trading days to fetch (today + N previous days)
HISTORY_DAYS = 5

# Participant display order
PARTICIPANTS = ["Client", "DII", "FII", "Pro"]

# Segment definitions: maps segment name → (long_col, short_col) from the CSV
SEGMENTS = OrderedDict([
    ("INDEX FUTURES",       ("Future Index Long",        "Future Index Short")),
    ("INDEX CALL OPTIONS",  ("Option Index Call Long",   "Option Index Call Short")),
    ("INDEX PUT OPTIONS",   ("Option Index Put Long",    "Option Index Put Short")),
    ("STOCK FUTURES",       ("Future Stock Long",        "Future Stock Short")),
    ("STOCK CALL OPTIONS",  ("Option Stock Call Long",   "Option Stock Call Short")),
    ("STOCK PUT OPTIONS",   ("Option Stock Put Long",    "Option Stock Put Short")),
])

# Instrument short names for the "Positions Bought/Sold" panel
INSTRUMENT_SHORT = {
    "INDEX FUTURES":      "Index Futures",
    "INDEX CALL OPTIONS": "Index Call",
    "INDEX PUT OPTIONS":  "Index Puts",
    "STOCK FUTURES":      "Stock Futures",
    "STOCK CALL OPTIONS": "Stock Call",
    "STOCK PUT OPTIONS":  "Stock Puts",
}


# ─── Data Fetching ───────────────────────────────────────────────────────────

def get_trading_days(reference_date: datetime, count: int) -> list[datetime]:
    """
    Walk backwards from reference_date to find `count` trading days.
    Skips weekends (Sat/Sun). Does NOT skip market holidays — if a CSV
    is missing for a weekday, the fetcher will simply skip that date.
    """
    days = []
    current = reference_date
    while len(days) < count:
        if current.weekday() < 5:  # Mon–Fri
            days.append(current)
        current -= timedelta(days=1)
    return days


def fetch_csv(date: datetime) -> pd.DataFrame | None:
    """Download and parse the participant-wise OI CSV for a given date."""
    date_str = date.strftime("%d%m%Y")
    url = BASE_URL.format(date_str)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        if resp.status_code != 200:
            return None
        # The first row is a title row; the actual header is the second row
        lines = resp.text.strip().split("\n")
        if len(lines) < 3:
            return None
        csv_text = "\n".join(lines[1:])  # skip title row
        df = pd.read_csv(io.StringIO(csv_text))
        # Clean column names (some have trailing whitespace)
        df.columns = [c.strip() for c in df.columns]
        # Clean Client Type values
        df["Client Type"] = df["Client Type"].str.strip()
        # Keep only the 4 participant rows
        df = df[df["Client Type"].isin(["Client", "DII", "FII", "Pro"])].copy()
        df = df.set_index("Client Type")
        return df
    except Exception as e:
        print(f"  ⚠ Error fetching {date.strftime('%d-%b-%Y')}: {e}")
        return None


def fetch_multi_day_data(reference_date: datetime, num_days: int = HISTORY_DAYS) -> dict:
    """
    Fetch OI data for multiple trading days.
    Returns dict: {datetime: DataFrame} ordered newest → oldest.
    """
    candidates = get_trading_days(reference_date, num_days + 5)  # extra buffer for holidays
    data = {}
    for day in candidates:
        if len(data) >= num_days:
            break
        print(f"  Fetching {day.strftime('%d-%b-%Y')}...", end=" ")
        df = fetch_csv(day)
        if df is not None:
            data[day] = df
            print("✓")
        else:
            print("✗ (no data)")
    return data


# ─── Metric Computation ─────────────────────────────────────────────────────

def compute_segment_table(
    dates: list[datetime],
    daily_data: dict[datetime, pd.DataFrame],
    long_col: str,
    short_col: str,
) -> list[dict]:
    """
    Compute per-participant table rows for one segment.
    
    Returns a list of dicts, one per participant, with keys:
      type, longs, long_action, shorts, short_action, net_flow,
      hist_0, hist_1, hist_2 (net flow for 3 previous days)
    """
    today = dates[0]
    yesterday = dates[1] if len(dates) > 1 else None
    today_df = daily_data[today]
    yest_df = daily_data.get(yesterday) if yesterday else None

    rows = []
    for ptype in PARTICIPANTS:
        row = {"type": ptype}

        # Today's raw positions
        longs_today = int(today_df.loc[ptype, long_col])
        shorts_today = int(today_df.loc[ptype, short_col])
        row["longs"] = longs_today
        row["shorts"] = shorts_today

        # Day-over-day action
        if yest_df is not None and ptype in yest_df.index:
            longs_yest = int(yest_df.loc[ptype, long_col])
            shorts_yest = int(yest_df.loc[ptype, short_col])
            long_chg = longs_today - longs_yest
            short_chg = shorts_today - shorts_yest
        else:
            long_chg = 0
            short_chg = 0

        row["long_action"] = long_chg
        row["short_action"] = short_chg
        row["net_flow"] = long_chg - short_chg

        # Historical net flows for past trading days
        hist_flows = []
        for i in range(1, len(dates)):
            d = dates[i]
            d_prev_idx = i + 1
            if d_prev_idx < len(dates):
                d_prev = dates[d_prev_idx]
                df_d = daily_data.get(d)
                df_dp = daily_data.get(d_prev)
                if df_d is not None and df_dp is not None and ptype in df_d.index and ptype in df_dp.index:
                    l_chg = int(df_d.loc[ptype, long_col]) - int(df_dp.loc[ptype, long_col])
                    s_chg = int(df_d.loc[ptype, short_col]) - int(df_dp.loc[ptype, short_col])
                    hist_flows.append(l_chg - s_chg)
                else:
                    hist_flows.append(None)
            else:
                hist_flows.append(None)

        # We want up to 3 historical columns
        while len(hist_flows) < 3:
            hist_flows.append(None)
        row["hist"] = hist_flows[:3]

        rows.append(row)
    return rows


def compute_positions_summary(
    dates: list[datetime],
    daily_data: dict[datetime, pd.DataFrame],
) -> list[dict]:
    """
    Compute the "Positions Bought / Sold Today (Net Shifts)" panel.
    
    For each participant × segment, determines:
    - Action: "Bought Net" if net position (longs - shorts) increased, "Sold Net" if decreased
    - Net Qty: change in (longs - shorts) from yesterday
    """
    today = dates[0]
    yesterday = dates[1] if len(dates) > 1 else None
    today_df = daily_data[today]
    yest_df = daily_data.get(yesterday) if yesterday else None

    rows = []
    for seg_name, (long_col, short_col) in SEGMENTS.items():
        for ptype in PARTICIPANTS:
            longs_today = int(today_df.loc[ptype, long_col])
            shorts_today = int(today_df.loc[ptype, short_col])
            net_today = longs_today - shorts_today

            if yest_df is not None and ptype in yest_df.index:
                longs_yest = int(yest_df.loc[ptype, long_col])
                shorts_yest = int(yest_df.loc[ptype, short_col])
                net_yest = longs_yest - shorts_yest
            else:
                net_yest = net_today  # no change

            net_qty = net_today - net_yest
            action = "Bought Net" if net_qty >= 0 else "Sold Net"

            rows.append({
                "type": ptype,
                "action": action,
                "instrument": INSTRUMENT_SHORT[seg_name],
                "net_qty": net_qty,
            })
    return rows


# ─── Report Generation ──────────────────────────────────────────────────────

def format_number(value):
    """Format number with comma separators."""
    if value is None:
        return "—"
    return f"{value:,}"


def format_signed(value):
    """Format number with +/- sign and commas."""
    if value is None:
        return "—"
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:,}"


def generate_report(
    reference_date: datetime,
    daily_data: dict[datetime, pd.DataFrame],
    output_dir: str = "output",
):
    """Generate the HTML dashboard report."""
    dates = sorted(daily_data.keys(), reverse=True)
    if not dates:
        print("❌ No data available to generate report.")
        return None

    print(f"\n📊 Generating dashboard for {dates[0].strftime('%d-%b-%Y')}...")

    # Compute segment tables
    segment_tables = {}
    for seg_name, (long_col, short_col) in SEGMENTS.items():
        segment_tables[seg_name] = compute_segment_table(
            dates, daily_data, long_col, short_col
        )

    # Compute positions summary
    positions = compute_positions_summary(dates, daily_data)

    # Fetch stock-wise buildup data
    buildup_data = {}
    try:
        buildup_data = fetch_all_buildup()
        if any(len(v) > 0 for v in buildup_data.values()):
            save_buildup_csv(buildup_data, dates[0].strftime("%Y-%m-%d"), output_dir)
    except Exception as e:
        print(f"  ⚠ Buildup data fetch failed: {e}")
        buildup_data = {}

    # Historical date labels (for column headers)
    hist_dates = []
    for i in range(1, min(4, len(dates))):
        hist_dates.append(dates[i].strftime("%-d-%b") if sys.platform != "win32" 
                          else dates[i].strftime("%#d-%b"))

    while len(hist_dates) < 3:
        hist_dates.append("—")

    # Setup Jinja2
    template_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")
    env = Environment(loader=FileSystemLoader(template_dir))
    env.filters["fmt"] = format_number
    env.filters["signed"] = format_signed
    template = env.get_template("dashboard.html")

    # Render
    html = template.render(
        title="DAILY INSTITUTIONAL F&O DATA METRIC",
        date_str=dates[0].strftime("%d-%b-%Y (%A)"),
        subtitle="Participant-wise OI Data from NSE | Post-Market EOD One-Pager",
        segments=SEGMENTS,
        segment_tables=segment_tables,
        positions=positions,
        hist_dates=hist_dates,
        today_date=dates[0].strftime("%#d-%b") if sys.platform == "win32" 
                   else dates[0].strftime("%-d-%b"),
        buildup_data=buildup_data,
    )

    # Save
    os.makedirs(output_dir, exist_ok=True)
    filename = f"dashboard_{dates[0].strftime('%Y-%m-%d')}.html"
    filepath = os.path.join(output_dir, filename)
    latest_path = os.path.join(output_dir, "latest.html")

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    with open(latest_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"  ✅ Saved: {filepath}")
    print(f"  ✅ Saved: {latest_path}")
    return filepath


# ─── Main ────────────────────────────────────────────────────────────────────

def main(date_str: str | None = None):
    """
    Main entry point.
    
    Args:
        date_str: Optional date string in DD-MM-YYYY format. Defaults to today.
    """
    if date_str:
        reference_date = datetime.strptime(date_str, "%d-%m-%Y")
    else:
        reference_date = datetime.now()

    print(f"🔄 Fetching F&O participant OI data (reference: {reference_date.strftime('%d-%b-%Y')})...")
    daily_data = fetch_multi_day_data(reference_date, HISTORY_DAYS)

    if not daily_data:
        print("❌ Could not fetch any data. Check your internet connection or try a different date.")
        return

    print(f"  📅 Got data for {len(daily_data)} trading days")
    filepath = generate_report(reference_date, daily_data)
    return filepath


if __name__ == "__main__":
    date_arg = sys.argv[1] if len(sys.argv) > 1 else None
    main(date_arg)

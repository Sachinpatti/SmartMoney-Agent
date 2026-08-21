# Daily Institutional F&O Data Dashboard

An automated Python dashboard that fetches participant-wise Open Interest (OI) data (FII, DII, Client, Pro) directly from the National Stock Exchange (NSE) archives, computes daily net positional changes across Futures & Options segments, and renders a modern, interactive HTML report.

---

## 🚀 Features

- **Automated Data Fetching**: Retrieves official daily F&O participant OI data from NSE archives.
- **Historical Comparison**: Compares today's data with the previous 5 trading days.
- **Institutional Segment Breakdown**:
  - Index Futures & Stock Futures
  - Index Call/Put Options & Stock Call/Put Options
- **Derived Analytics**:
  - Positions Bought / Sold (Day-over-Day changes)
  - Long vs. Short Open Interest ratios
  - Net positional stance per participant category (FII, DII, Pro, Client)
- **One-Click Execution**: Double-click `.bat` launcher for Windows (auto creates virtual environment, updates dependencies, generates report, and opens the dashboard in your browser).

---

## 📋 Prerequisites

- **Python 3.10 or higher** installed and added to your system `PATH`.
- **Git** (optional, for automatic updates).

---

## ⚡ Quick Start (Windows)

### Option 1: One-Click Launcher (Recommended)
Simply double-click:
```text
run_dashboard.bat
```
*(or double-click `run.bat`)*

This will automatically:
1. Pull latest updates from GitHub (if cloned as a Git repository).
2. Set up the isolated Python virtual environment (`movement_env`).
3. Install required packages (`pandas`, `requests`, `jinja2`).
4. Generate the latest dashboard and launch it in your default web browser.

---

### Option 2: Manual Command Line

1. **Create and activate a virtual environment:**
   ```bash
   python -m venv movement_env
   # On Windows:
   movement_env\Scripts\activate
   # On Linux/macOS:
   source movement_env/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the dashboard generator:**
   ```bash
   # Generate for the latest available trading day and open in browser:
   python run_daily.py

   # Generate for a specific date (DD-MM-YYYY):
   python run_daily.py 20-08-2026

   # Generate without auto-opening browser:
   python run_daily.py --no-open
   ```

---

## 📁 Project Structure

```text
daily_dashboard/
├── .gitignore              # Git ignore rules for virtualenv, cache, & output
├── README.md               # Documentation & setup guide
├── requirements.txt        # Python package dependencies
├── run_dashboard.bat       # One-click Windows runner
├── run.bat                 # Shortcut to run_dashboard.bat
├── run_daily.py            # CLI wrapper with auto browser launch
├── fetch_data.py           # Core logic for NSE fetching & metric computation
├── templates/
│   └── dashboard.html      # Jinja2 template for the interactive dashboard
└── output/
    └── .gitkeep            # Output directory for generated HTML reports
```

---

## 📊 Output

Generated reports are saved in the `output/` folder:
- `output/latest.html` — Always points to the most recently generated report.
- `output/dashboard_YYYY-MM-DD.html` — Historical report for the specific date.

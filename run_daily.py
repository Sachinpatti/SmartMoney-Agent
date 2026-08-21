"""
Daily Dashboard Runner

Convenience script to generate today's F&O dashboard and optionally open it in the browser.

Usage:
    python run_daily.py              # Generate for today (latest available)
    python run_daily.py 20-08-2026   # Generate for a specific date
    python run_daily.py --no-open    # Don't auto-open in browser
"""

import io
import sys
# Force UTF-8 stdout on Windows to handle emoji characters
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

import os
import webbrowser
from fetch_data import main as generate_dashboard


def run():
    date_str = None
    auto_open = True

    for arg in sys.argv[1:]:
        if arg == "--no-open":
            auto_open = False
        else:
            date_str = arg

    print("=" * 60)
    print("  📊 DAILY INSTITUTIONAL F&O DATA DASHBOARD")
    print("=" * 60)
    print()

    filepath = generate_dashboard(date_str)

    if filepath and auto_open:
        abs_path = os.path.abspath(filepath)
        print(f"\n🌐 Opening in browser: {abs_path}")
        webbrowser.open(f"file:///{abs_path}")
    elif filepath:
        print(f"\n📁 Report saved at: {os.path.abspath(filepath)}")
    else:
        print("\n❌ No report was generated.")

    print()
    print("=" * 60)


if __name__ == "__main__":
    run()

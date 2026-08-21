"""
Stock-wise F&O Buildup Data Fetcher

Fetches NSE's stock-wise F&O buildup categories — the closest official,
symbol-level proxy for bullish/bearish signals. NSE classifies stocks based
on price + open interest change:

    Long Buildup    -> price UP   + OI UP    (Bullish — fresh longs)
    Short Covering  -> price UP   + OI DOWN  (Bullish — shorts exiting)
    Short Buildup   -> price DOWN + OI UP    (Bearish — fresh shorts)
    Long Unwinding  -> price DOWN + OI DOWN  (Bearish — longs exiting)

NOTE: This is stock-level data across ALL participants combined.
NSE does not publish FII/DII/Pro attribution at the individual stock level.

The NSE live-analysis API is only reliably available during/shortly after
market hours (9:15–15:30 IST). After-hours runs will likely get 403/404.
"""

import csv
import os
import time
import requests
from collections import OrderedDict


# ─── Configuration ───────────────────────────────────────────────────────────

BASE_URL = "https://www.nseindia.com"
HOME_URL = f"{BASE_URL}/"
FO_SECURITIES_URL = f"{BASE_URL}/api/live-analysis-fo-securities"

# NSE's "index" query-param values for each buildup category.
# OrderedDict to control rendering order: bullish categories first.
FO_CATEGORIES = OrderedDict([
    ("Long Buildup",   "foSecStockLongBuildup"),
    ("Short Covering", "foSecStockShortCovering"),
    ("Short Buildup",  "foSecStockShortBuildup"),
    ("Long Unwinding", "foSecStockLongUnwinding"),
])

# Bias and color metadata per category (used in template rendering)
CATEGORY_META = {
    "Long Buildup":   {"bias": "Bullish",  "color_var": "green"},
    "Short Covering":  {"bias": "Bullish",  "color_var": "green"},
    "Short Buildup":   {"bias": "Bearish",  "color_var": "red"},
    "Long Unwinding":  {"bias": "Bearish",  "color_var": "red"},
}

# Full browser-like headers — the /api/ endpoints have stricter bot detection
# than the /content/ CSV archives used by fetch_data.py
SESSION_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,"
              "image/avif,image/webp,image/apng,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
}

API_HEADERS = {
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.nseindia.com/market-data/live-analysis-most-active-securities",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-origin",
}


# ─── Session & Fetch ────────────────────────────────────────────────────────

def build_nse_session() -> requests.Session:
    """
    Warm up a session against the NSE homepage to acquire cookies
    (nseappid, nsit, etc.) that the API endpoints require.
    """
    session = requests.Session()
    session.headers.update(SESSION_HEADERS)
    try:
        resp = session.get(HOME_URL, timeout=10)
        if resp.status_code != 200:
            print(f"  ⚠ NSE homepage returned {resp.status_code} (bot-blocked?)")
    except Exception as e:
        print(f"  ⚠ NSE homepage warm-up failed: {e}")
    time.sleep(1.5)  # let cookies settle
    # Switch to API headers for subsequent calls
    session.headers.update(API_HEADERS)
    return session


def fetch_category(session: requests.Session, index_value: str) -> list[dict]:
    """
    Call one live-analysis-fo-securities category and return its data rows.
    Returns empty list on any failure.
    """
    resp = session.get(
        FO_SECURITIES_URL,
        params={"index": index_value},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    return data.get("data", [])


def _pick(raw: dict, *keys, default=None):
    """Pick the first available key from raw dict."""
    for k in keys:
        if k in raw and raw[k] not in (None, ""):
            return raw[k]
    return default


def normalize_row(raw: dict, category: str) -> dict:
    """
    Map NSE's raw field names to a clean, consistent schema.
    Uses fallback keys since NSE has changed field names before.
    """
    meta = CATEGORY_META[category]
    return {
        "symbol": _pick(raw, "symbol", "underlying", default="?"),
        "category": category,
        "bias": meta["bias"],
        "ltp": _pick(raw, "lastPrice", "latestPrice", "ltp", default=0),
        "price_change_pct": _pick(raw, "pChange", "percentPriceChange",
                                  "priceChangePct", default=0),
        "oi_change_pct": _pick(raw, "changeinOpenInterest", "percentOiChange",
                               "oiChangePercentage", "oiChangePct", default=0),
        "open_interest": _pick(raw, "openInterest", "latestOI", "oi", default=0),
    }


def fetch_all_buildup() -> dict[str, list[dict]]:
    """
    Fetch all 4 buildup categories from NSE.

    Returns dict: {category_name: [normalized_row, ...]}
    Each category list is sorted by |oi_change_pct| descending.
    Failed categories return empty lists.
    """
    print("\n🔄 Fetching stock-wise F&O buildup data...")
    session = build_nse_session()

    result = {}
    for category, index_value in FO_CATEGORIES.items():
        try:
            raw_rows = fetch_category(session, index_value)
            normalized = [normalize_row(r, category) for r in raw_rows]
            # Sort by |OI change %| descending
            normalized.sort(
                key=lambda r: abs(float(r.get("oi_change_pct") or 0)),
                reverse=True,
            )
            result[category] = normalized
            print(f"  ✓ {category}: {len(normalized)} stocks")
        except Exception as e:
            result[category] = []
            print(f"  ✗ {category}: failed ({e})")
        time.sleep(1.5)  # gap between calls to avoid rate-limiting

    total = sum(len(v) for v in result.values())
    if total == 0:
        print("  ⚠ No buildup data fetched (NSE may be unavailable after hours)")
    else:
        print(f"  📊 Total: {total} stocks across {len(result)} categories")

    return result


# ─── CSV Output ──────────────────────────────────────────────────────────────

def save_buildup_csv(
    buildup_data: dict[str, list[dict]],
    date_str: str,
    output_dir: str = "output",
) -> str | None:
    """
    Save combined buildup data to output/buildup_<date>.csv.
    Returns filepath, or None if no data.
    """
    all_rows = []
    for category_rows in buildup_data.values():
        all_rows.extend(category_rows)

    if not all_rows:
        return None

    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, f"buildup_{date_str}.csv")

    fieldnames = ["symbol", "category", "bias", "ltp", "price_change_pct",
                  "oi_change_pct", "open_interest"]
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"  ✅ Buildup CSV: {filepath}")
    return filepath

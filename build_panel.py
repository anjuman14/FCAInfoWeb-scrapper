"""Turn the raw FCAInfoWeb CSVs into a state x date panel.

The scraper saves every table on each daily report page (``data_DD_MM_YYYY_<i>.csv``).
This script finds the state-wise price table in each file automatically (no manual
copying), keeps only genuine States/UTs (the site's Average/Maximum/Minimum/Modal
summary rows are dropped), and writes one tidy CSV.

Example:
    python src/build_panel.py --raw data/raw --out data/processed/panel_data.csv
"""
import argparse
import re
from pathlib import Path

import pandas as pd

STATES = [
    "Andaman and Nicobar", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar",
    "Chandigarh", "Chhattisgarh", "Delhi", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
    "Odisha", "Puducherry", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
]
STATE_LOOKUP = {s.lower(): s for s in STATES}

# Column order of the state-wise table on the portal (after the saved index column).
COMMODITIES = [
    "Rice", "Wheat", "Atta (Wheat)", "Gram Dal", "Tur/Arhar Dal", "Urad Dal",
    "Moong Dal", "Masoor Dal", "Sugar", "Milk @", "Groundnut Oil (Packed)",
    "Mustard Oil (Packed)", "Vanaspati (Packed)", "Soya Oil (Packed)",
    "Sunflower Oil (Packed)", "Palm Oil (Packed)", "Gur", "Tea Loose",
    "Salt Pack (Iodised)", "Potato", "Onion", "Tomato",
]

FILE_RE = re.compile(r"data_(\d{2})_(\d{2})_(\d{4})_(\d+)\.csv$")


def read_state_table(path):
    """Return the state-wise price rows of one saved CSV, or None if it has none."""
    try:
        raw = pd.read_csv(path, header=None, dtype=str)
    except (pd.errors.ParserError, pd.errors.EmptyDataError):
        return None
    if raw.shape[1] < len(COMMODITIES) + 2:  # saved index + state + commodities
        return None

    block = raw.iloc[:, 1 : len(COMMODITIES) + 2].copy()
    block.columns = ["State"] + COMMODITIES
    key = block["State"].str.strip().str.lower()
    block = block.loc[key.isin(list(STATE_LOOKUP))].copy()
    if block.empty:
        return None

    block["State"] = key.loc[block.index].map(STATE_LOOKUP)
    for col in COMMODITIES:
        block[col] = pd.to_numeric(block[col].str.replace(",", "", regex=False), errors="coerce")
    return block.reset_index(drop=True)


def build_panel(raw_dir):
    best = {}  # date -> table with the most state rows
    n_files = 0
    for path in sorted(Path(raw_dir).glob("data_*.csv")):
        match = FILE_RE.search(path.name)
        if not match:
            continue
        n_files += 1
        day, month, year, _ = match.groups()
        date = pd.Timestamp(year=int(year), month=int(month), day=int(day))
        table = read_state_table(path)
        if table is None:
            continue
        if date not in best or len(table) > len(best[date]):
            best[date] = table

    if not best:
        raise SystemExit(f"No state-wise price tables found in {raw_dir} ({n_files} files checked).")

    frames = [t.assign(Date=d) for d, t in best.items()]
    panel = pd.concat(frames, ignore_index=True)
    panel = panel[["State", "Date"] + COMMODITIES].sort_values(["State", "Date"]).reset_index(drop=True)

    expected = pd.date_range(panel["Date"].min(), panel["Date"].max())
    missing_days = expected.difference(panel["Date"].unique())
    print(f"Files checked: {n_files} | dates with a state table: {panel['Date'].nunique()}")
    print(f"Date range: {panel['Date'].min().date()} to {panel['Date'].max().date()}")
    if len(missing_days):
        print(f"Days in range with no state table ({len(missing_days)}): "
              + ", ".join(d.strftime('%Y-%m-%d') for d in missing_days))
    print(f"States/UTs: {panel['State'].nunique()} | rows: {len(panel)}")
    share = panel[COMMODITIES].isna().mean().sort_values(ascending=False).head(5)
    print("Share of missing prices (top 5):")
    print((share * 100).round(1).astype(str) + "%")
    return panel


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw", default="data/raw", help="Folder with the scraped CSVs")
    parser.add_argument("--out", default="data/processed/panel_data.csv", help="Output CSV")
    args = parser.parse_args()

    panel = build_panel(args.raw)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    panel.to_csv(out, index=False)
    print(f"Saved {out}")


if __name__ == "__main__":
    main()

# FCAInfoWeb Retail Price Scraper

A Scrapy spider that collects **daily retail price reports** from the Department of Consumer Affairs' price monitoring portal ([fcainfoweb.nic.in](https://fcainfoweb.nic.in/reports/report_menu_web.aspx)). It walks through the site's report menu, requests the report for each date in a range, and saves every table on the page as a CSV file.

## What it does

1. Opens the report menu and selects **Retail → Price report** in English.
2. Selects the **Daily Prices** report option.
3. Loops over every date from the start date to the end date (default: 1 Feb 2020 to 30 Apr 2020).
4. Submits **Get Data** for each date.
5. Parses all HTML tables in the response with `pandas.read_html` and saves each one as `data_<DD_MM_YYYY>_<table index>.csv`.

## Requirements

- Python 3.8+
- [Scrapy](https://scrapy.org/)
- [pandas](https://pandas.pydata.org/)
- [lxml](https://lxml.de/) (used by `pandas.read_html`)

## Installation

```bash
git clone https://github.com/anjuman14/fcainfoweb-retail-price-scraper.git
cd fcainfoweb-retail-price-scraper
pip install -r requirements.txt
```

`requirements.txt`:

```
scrapy
pandas
lxml
```

## Usage

```bash
python scrape.py
```

Progress is printed as each file is saved. Output files are written to the `OUTPUT_DIR` folder set in the script.

## Configuration

Edit these in `scrape.py` before running:

- **Date range:** `start_date` and `end_date` in `step3()`.
- **Output folder:** the path in `parse_table()`. Use a relative folder such as `output/` and create it first, otherwise saving will fail.
- **Politeness:** add `DOWNLOAD_DELAY` and a lower `CONCURRENT_REQUESTS` via `CrawlerRunner(settings={...})` to reduce load on the server.

## Output

One CSV per table per date, for example:

```
output/data_01_02_2020_0.csv
output/data_01_02_2020_1.csv
```

Table contents (commodities, centres, prices) are whatever the portal shows for that date. Files can be combined later with pandas, using the date in the filename as an identifier.

## Limitations

- The form field names are tied to the portal's current ASP.NET page, so the spider will break if the site changes.
- Dates with no published report may return empty or unexpected tables.
- The script is written to run as a plain Python file with the Twisted reactor. It will not run twice in the same Jupyter session, because the reactor cannot be restarted.

## Disclaimer

For research and educational use. Please respect the portal's terms of use and avoid heavy request rates.

## Author

Anjuman · [GitHub](https://github.com/anjuman14)

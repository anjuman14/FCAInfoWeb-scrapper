"""Scrape daily retail price reports from FCAInfoWeb (Dept. of Consumer Affairs).

For every date in the requested range the spider walks the report menu
(Retail -> Price report -> Daily Prices), submits the date, and saves every
HTML table on the result page as ``data_<DD>_<MM>_<YYYY>_<table index>.csv``.

Example:
    python src/scrape_fca_prices.py --start 2020-02-01 --end 2020-04-30 --out data/raw
"""
import argparse
from datetime import datetime, timedelta
from io import StringIO
from pathlib import Path

import pandas as pd
import scrapy
from scrapy import FormRequest
from scrapy.crawler import CrawlerProcess

MENU_URL = "https://fcainfoweb.nic.in/reports/report_menu_web.aspx"


class PricesSpider(scrapy.Spider):
    name = "prices"

    def __init__(self, start, end, out_dir, url=MENU_URL, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.start_urls = [url]
        self.first_date = start
        self.last_date = end
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def parse(self, response):
        data = {
            "ctl00_MainContent_ToolkitScriptManager1_HiddenField": "",
            "ctl00$MainContent$Ddl_Rpt_type": "Retail",
            "ctl00$MainContent$ddl_Language": "English",
            "ctl00$MainContent$Rbl_Rpt_type": "Price report",
        }
        yield FormRequest.from_response(response, formdata=data, callback=self.step2)

    def step2(self, response):
        data = {"ctl00$MainContent$Ddl_Rpt_Option0": "Daily Prices"}
        yield FormRequest.from_response(response, formdata=data, callback=self.step3)

    def step3(self, response):
        day = self.first_date
        while day <= self.last_date:
            formatted = day.strftime("%d/%m/%Y")
            data = {
                "ctl00$MainContent$Txt_FrmDate": formatted,
                "ctl00$MainContent$btn_getdata1": "Get Data",
            }
            yield FormRequest.from_response(
                response,
                formdata=data,
                callback=self.parse_table,
                meta={"date": formatted},
                dont_filter=True,
            )
            day += timedelta(days=1)

    def parse_table(self, response):
        date = response.meta["date"]
        try:
            tables = pd.read_html(StringIO(response.text))
        except ValueError:
            self.logger.warning("No tables found for %s", date)
            return
        stamp = date.replace("/", "_")
        for i, table in enumerate(tables):
            path = self.out_dir / f"data_{stamp}_{i}.csv"
            table.to_csv(path)
            self.logger.info("Saved %s", path)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", default="2020-02-01", help="First date, YYYY-MM-DD (default: 2020-02-01)")
    parser.add_argument("--end", default="2020-04-30", help="Last date, YYYY-MM-DD (default: 2020-04-30)")
    parser.add_argument("--out", default="data/raw", help="Output folder for the CSV files (default: data/raw)")
    parser.add_argument("--url", default=MENU_URL, help="Report menu URL (override only for testing)")
    parser.add_argument("--delay", type=float, default=1.0, help="Seconds between requests (default: 1)")
    return parser.parse_args()


def main():
    args = parse_args()
    start = datetime.strptime(args.start, "%Y-%m-%d")
    end = datetime.strptime(args.end, "%Y-%m-%d")
    if end < start:
        raise SystemExit("--end must not be earlier than --start")

    process = CrawlerProcess(
        settings={
            "DOWNLOAD_DELAY": args.delay,
            "CONCURRENT_REQUESTS": 4,
            "RETRY_TIMES": 3,
            "LOG_LEVEL": "INFO",
        }
    )
    process.crawl(PricesSpider, start=start, end=end, out_dir=args.out, url=args.url)
    process.start()


if __name__ == "__main__":
    main()

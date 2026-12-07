import scrapy
from scrapy.crawler import CrawlerRunner
from scrapy import FormRequest
from twisted.internet import reactor, defer
from datetime import datetime, timedelta
import pandas as pd

class PricesSpider(scrapy.Spider):
    name = 'prices'
    start_urls = ['https://fcainfoweb.nic.in/reports/report_menu_web.aspx']

    def parse(self, response):
        data = {
            'ctl00_MainContent_ToolkitScriptManager1_HiddenField': '',
            'ctl00$MainContent$Ddl_Rpt_type': 'Retail',
            'ctl00$MainContent$ddl_Language': 'English',
            'ctl00$MainContent$Rbl_Rpt_type': 'Price report',
        }
        yield FormRequest.from_response(response, formdata=data, callback=self.step2)

    def step2(self, response):
        data = {
            'ctl00$MainContent$Ddl_Rpt_Option0': 'Daily Prices'
        }
        yield FormRequest.from_response(response, formdata=data, callback=self.step3)

    def step3(self, response):
        start_date = datetime(2020, 2, 1)
        end_date = datetime(2020, 4, 30)
        delta = timedelta(days=1)

        current_date = start_date
        while current_date <= end_date:
            formatted_date = current_date.strftime('%d/%m/%Y')
            data = {
                'ctl00$MainContent$Txt_FrmDate': formatted_date,
                'ctl00$MainContent$btn_getdata1': 'Get Data'
            }
            yield FormRequest.from_response(response, formdata=data, callback=self.parse_table, meta={'date': formatted_date}, dont_filter=True)
            current_date += delta

    def parse_table(self, response):
        date = response.meta['date']
        dfs = pd.read_html(response.text)
        for i, df in enumerate(dfs):
            filename = f'D:\\Study material\\New folder\\Biswajit\\Panel Data\\Wage Labour\\data_{date.replace("/", "_")}_{i}.csv'
            df.to_csv(filename)
            print(f'Saved {filename}')

@defer.inlineCallbacks
def crawl():
    runner = CrawlerRunner()
    yield runner.crawl(PricesSpider)
    reactor.stop()

def run_spider():
    reactor.callFromThread(lambda: defer.ensureDeferred(crawl()))

# Global flag to track if the reactor is already running
if not reactor.running:
    run_spider()
    reactor.run()
else:
    print("Reactor already running")

# India's COVID-19 Lockdown and Retail Food Prices

How did food prices move around India's nationwide lockdown of March 2020, and did perishable and non-perishable goods behave differently?

This repository contains the full pipeline: scraping daily retail prices from the Department of Consumer Affairs, building a state-by-date panel, and estimating state fixed-effects regressions with figures and tables.

## Data

- **Source:** Department of Consumer Affairs, Government of India, [FCAInfoWeb](https://fcainfoweb.nic.in/reports/report_menu_web.aspx) (Retail > Price report > Daily Prices).
- **Period:** 1 February to 30 April 2020, daily.
- **Coverage:** 22 commodities across States/UTs, grouped as:

| Group | Commodities |
|---|---|
| Perishable | Milk, Potato, Onion, Tomato |
| Other non-perishable | Rice, Wheat, Atta, Gur, Loose tea, Iodised salt, Sugar |
| Pulses | Gram, Tur/Arhar, Urad, Moong, Masoor dal |
| Oils | Groundnut, Mustard, Vanaspati, Soya, Sunflower, Palm (packed) |

The processed panel is in [`data/processed/panel_data.csv`](data/processed/panel_data.csv), so the analysis can be reproduced without re-scraping. Prices are in rupees per kg (per litre for milk and oils).

## Method

For each state *i* and day *t*:

```
log(price_it) = β · Post_t + α_i + ε_it          (1)
log(price_it) = β · Post_t + γ · Week_t + α_i + ε_it   (2)
```

- `Post_t` = 1 from **25 March 2020**, the first day the lockdown was in force (it was announced on 24 March; 24 March is run as a robustness check).
- `α_i` are state fixed effects. Standard errors are **clustered by state**.
- Prices are in logs, so `β` is read as an approximate percentage change. Specification (2) adds a linear weekly trend.
- **Category outcomes** are indices: the average, over a category's items, of log price minus that state's own pre-lockdown average for the item. This keeps expensive items (e.g. tea) from dominating and stops missing items from shifting the average.
- **Missing prices** are linearly interpolated within each state over time, never across states. Results are also reported on observed prices only.
- The States/UTs are the genuine states and union territories only. The portal's *Average / Maximum / Minimum / Modal* summary rows are removed.

## Repository structure

```
├── data/
│   ├── raw/                  # scraper output (not tracked)
│   └── processed/panel_data.csv
├── src/
│   ├── scrape_fca_prices.py  # Scrapy spider: one report per day
│   ├── build_panel.py        # raw CSVs -> state x date panel
│   └── analysis.py           # regressions, tables, figures
├── results/                  # summary.md and regression CSVs
├── figures/
├── requirements.txt
└── LICENSE
```

## Reproducing the results

```bash
git clone https://github.com/anjuman14/covid-lockdown-food-prices.git
cd covid-lockdown-food-prices
pip install -r requirements.txt

# Optional: re-scrape the raw data (takes a while; the script waits 1 s between requests)
python src/scrape_fca_prices.py --start 2020-02-01 --end 2020-04-30 --out data/raw
python src/build_panel.py --raw data/raw --out data/processed/panel_data.csv

# Run the analysis on the processed panel
python src/analysis.py --data data/processed/panel_data.csv
```

Useful options for `analysis.py`: `--cutoff 2020-03-24` to change the lockdown date and `--no-interpolate` to use observed prices only.

## Results

Full tables, including every commodity and robustness checks, are in [`results/summary.md`](results/summary.md).

![Category price indices](figures/category_trends.png)

![Commodity-level estimates](figures/commodity_coefficients.png)

State-wise changes and individual commodity trends: [`figures/state_changes.png`](figures/state_changes.png), [`figures/commodity_trends.png`](figures/commodity_trends.png).

## Limitations

- All states entered the lockdown on the same date, so `β` is a **before/after difference**, not a causal effect. It cannot be separated from seasonal movements (harvest and summer patterns) or other developments in February to April 2020, such as panic buying. The weekly-trend specification helps with smooth trends only.
- The window is short (about 12 weeks), with only about 7 weeks before the lockdown.
- Prices come from reporting centres chosen by the Department, and some State/commodity/day combinations are missing. Interpolation fills gaps inside a state's series, and the no-interpolation results are shown alongside.
- Pooling items can hide opposing movements within a category (for example, one vegetable rising while another falls), so check the commodity-level results.

## Data and ethics

The data are published by the Government of India. Please follow the portal's terms of use and keep request rates low when scraping.

## Author

Anjuman · [GitHub](https://github.com/anjuman14)

Released under the [MIT License](LICENSE).

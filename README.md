# Woolies Scraper

A personal Playwright script for exporting Woolworths past-shop history to JSON.

The script uses an existing Zen Browser / Firefox cookie database to authenticate, opens Woolworths in Playwright, walks through past shops, and writes product data for each shop date.

## Status

This is a personal utility, not a packaged product. Woolworths markup and browser profile paths can change, so expect to adjust selectors or cookie paths before running it on a new machine.

## What it exports

For each past shop, the JSON output includes product fields such as:

- name
- price
- price per unit
- product URL
- image URL

Debug screenshots and HTML captures are written alongside the JSON output when selectors fail or `--debug` is enabled.

## Requirements

- Python 3.10+
- Playwright for Python
- `python-dateutil`
- A logged-in Zen Browser / Firefox profile with Woolworths cookies

Install the Python dependencies and browser runtime:

```bash
pip install playwright python-dateutil
playwright install firefox
```

## Configure cookies

Point `ZEN_COOKIES_PATH` at your local Zen / Firefox `cookies.sqlite` file:

```bash
export ZEN_COOKIES_PATH="/path/to/profile/cookies.sqlite"
```

Close the browser before running if the cookie database is locked.

## Usage

```bash
python woolies_scraper.py
```

Limit how far back to scrape:

```bash
python woolies_scraper.py --days 30
python woolies_scraper.py --weeks 8
python woolies_scraper.py --months 6
```

Enable extra screenshots:

```bash
python woolies_scraper.py --debug
```

Each run creates a timestamped `screenshots_YYYYMMDD_HHMMSS/` directory containing the final JSON export and any debug artifacts.

## Privacy notes

The script reads local browser cookies and exports grocery history. Do not commit generated screenshots, HTML dumps, cookies, or JSON exports unless you have deliberately reviewed them.

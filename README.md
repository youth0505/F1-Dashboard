<<<<<<< HEAD
# Formula 1 Race Results Dashboard

DSCI 510 project by Lingfei Zhu. It fetches Formula 1 race results from a public API, cleans them with pandas, answers three questions with pandas and NumPy, and builds charts and an HTML report.

## Data source

- **API**: Jolpica F1 API (Ergast-compatible), fetched with `requests`
- **Documentation**: https://github.com/jolpica/jolpica-f1/blob/main/docs/README.md
- **Access date**: 2026-11-30
- **Type of data**: JSON. Race results, sprint results and the race calendar for seasons 2021–2026 (driver, team, grid position, finishing position, points, laps, status). The 2026 season was still in progress on the access date (22 of 23 rounds).
- **Authentication**: no API key; a custom `User-Agent` header is required.
- **Rate limits**: 4 requests per second and 500 requests per hour. The code waits 1 second between requests and retries after an HTTP 429 response.

The original proposal is in [docs/Lingfei_Zhu_Project_Proposal.md](docs/Lingfei_Zhu_Project_Proposal.md). It planned 2022–2025; the project uses 2021–2026.

## Project questions

1. Which drivers have the highest total points and best average finishing positions in a selected season? Which constructors have the highest total points?
2. Which drivers gain or lose the most positions from the starting grid to the classified finish?
3. Among classified finishers, how strongly are grid position and finishing position related?

## Setup

Python 3.10 or newer.

```
pip install -r requirements.txt
```

## How to run

```
python main.py fetch [--refresh]   # download raw JSON from the API into data/raw/
python main.py process             # raw JSON -> cleaned CSVs in data/processed/, prints data checks
python main.py analyze [season]    # run the analysis, print key results, save results/tables/
python main.py report [season]     # analysis + charts + results/report.html
python main.py dashboard           # interactive dashboard: results/dashboard.html
python main.py all [season]        # fetch -> process -> analysis -> report -> dashboard
```

- `season` is optional. Without it, the latest finished season is used (2025).
- The raw data is already cached in `data/raw/`, so `fetch` skips seasons that are complete in `data/raw/manifest.json` and makes no requests. Use `--refresh` to download everything again (then update the access date above).


## Outputs

- `results/dashboard.html`: the interactive dashboard. Choose a season, a driver and a team to see standings, summary statistics and charts. All numbers are computed in Python and embedded in the page. Open it in a browser.
- `results/report.html`: data overview, Q1–Q3 with auto-generated conclusions, tables and charts, and method notes. Open it in a browser.
- `results/figures/`: 8 charts (driver and team points, points progression, gainers/losers, gain by grid group, grid vs finish scatter, correlation by season, finish by grid slot).
- `results/tables/`: the tables behind the report, plus `data_quality.csv` from the processing checks.
=======
# F1-Dashboard
Project for DSCI510

## documents
### python
1. data_fetch.py
2. data_process.py
### data
1. f1_results_2022_2026.csv
>>>>>>> origin/main

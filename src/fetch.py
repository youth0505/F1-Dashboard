# IMPORT PACKAGES
import requests
import json
import time
from datetime import datetime, timezone
from pathlib import Path

# send one GET request and return the parsed JSON, retrying on errors
def fetch_json(url, params):
    for attempt in range(1, 6):
        try:
            resp = requests.get(url, params=params, headers={"User-Agent": "DSCI510F1Dashboard/1.0"},
                                timeout=20)
        except requests.RequestException as err:
            wait = 5 * attempt
            print(f"  request failed ({err}), retry {attempt}/5 in {wait}s")
            time.sleep(wait)
            continue

        if resp.status_code == 429:
            try:
                wait = int(resp.headers.get("Retry-After", 30))
            except ValueError:
                wait = 30
            print(f"  rate limited (429), retry {attempt}/5 in {wait}s")
            time.sleep(wait)
            continue

        try:
            resp.raise_for_status()
        except requests.RequestException as err:
            wait = 5 * attempt
            print(f"  bad response ({err}), retry {attempt}/5 in {wait}s")
            time.sleep(wait)
            continue

        try:
            return resp.json()
        except ValueError:
            wait = 5 * attempt
            print(f"  response from {resp.url} is not valid JSON, "
                  f"retry {attempt}/5 in {wait}s")
            time.sleep(wait)

    raise RuntimeError(f"Giving up on {url} {params} after 5 attempts")


# yield (offset, page_json) for every page of an endpoint
def iter_pages(url):
    offset = 0
    while True:
        params = {"limit": 100, "offset": offset}
        data = fetch_json(url, params)
        yield offset, data

        total = int(data["MRData"]["total"])
        offset += 100
        if offset >= total:
            break
        time.sleep(1)


# write a dict to a JSON file
def save_json(data, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# current time as an ISO string in UTC
def now_utc():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# fetch every page of results for one season and save each page
def fetch_endpoint(season, name, url):
    season_dir = Path("data/raw") / str(season)
    season_dir.mkdir(parents=True, exist_ok=True)

    for old_file in season_dir.glob(f"{name}_*.json"):
        old_file.unlink()

    pages = 0
    total = 0
    for offset, data in iter_pages(url):
        save_json(data, season_dir / f"{name}_{offset:03d}.json")
        pages += 1
        total = int(data["MRData"]["total"])

    return {"url": url, "pages": pages, "total": total, "fetched_at": now_utc()}


# fetch the race calendar for one season
def fetch_schedule(season, url):
    season_dir = Path("data/raw") / str(season)
    season_dir.mkdir(parents=True, exist_ok=True)

    data = fetch_json(url, {"limit": 100, "offset": 0})
    save_json(data, season_dir / "schedule.json")
    total = int(data["MRData"]["total"])
    if total > 100:
        print(f"  warning: schedule for {season} has {total} races, more than one page")

    return {"url": url, "pages": 1, "total": total, "fetched_at": now_utc()}


# read manifest.json, return an empty dict if it doesn't exist yet
def load_manifest():
    try:
        with open("data/raw/manifest.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


# write manifest.json
def save_manifest(manifest):
    save_json(manifest, "data/raw/manifest.json")


# fetch all seasons, skip already complete in the manifest
def fetch_all(refresh=False):
    manifest = load_manifest()
    endpoint_names = ["results", "sprint", "schedule"]

    for season in range(2021, 2027):
        key = str(season)
        cached = manifest.get(key, {})
        is_complete = all(name in cached for name in endpoint_names)
        if is_complete and not refresh:
            print(f"skip {season} (cached)")
            continue

        print(f"fetching {season} ...")
        manifest.pop(key, None)
        save_manifest(manifest)

        season_info = {}
        season_info["results"] = fetch_endpoint(season, "results", f"https://api.jolpi.ca/ergast/f1/{season}/results.json")
        time.sleep(1)
        season_info["sprint"] = fetch_endpoint(season, "sprint", f"https://api.jolpi.ca/ergast/f1/{season}/sprint.json")
        time.sleep(1)
        season_info["schedule"] = fetch_schedule(season, f"https://api.jolpi.ca/ergast/f1/{season}/races.json")
        time.sleep(1)

        manifest[key] = season_info
        save_manifest(manifest)
        print(f"{season} done")

    print_summary(manifest)


# print total and page count for every season and endpoint
def print_summary(manifest):
    print()
    print(f"{'season':<8}{'endpoint':<10}{'total':>6}{'pages':>7}")
    for season in range(2021, 2027):
        season_info = manifest.get(str(season), {})
        for name, info in season_info.items():
            print(f"{season:<8}{name:<10}{info['total']:>6}{info['pages']:>7}")

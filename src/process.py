# IMPORT PACKAGES
import json
import numpy as np
import pandas as pd
from pathlib import Path


RACE_RENAME = {
    "raceName": "race_name",
    "Circuit.circuitId": "circuit_id",
    "Circuit.circuitName": "circuit_name",
    "Circuit.Location.country": "country",
    "Circuit.Location.locality": "locality",
    "Driver.driverId": "driver_id",
    "Driver.code": "driver_code",
    "Driver.nationality": "driver_nationality",
    "Constructor.constructorId": "team_id",
    "Constructor.name": "team",
    "grid": "grid_position",
    "position": "finish_position",
    "positionText": "position_text",
    "points": "race_points",
}

RACE_COLUMNS = [
    "season", "round", "race_name", "date", "circuit_id", "circuit_name",
    "country", "locality", "driver_id", "driver_code", "driver",
    "driver_nationality", "team_id", "team", "grid_position", "pit_lane_start",
    "finish_position", "position_text", "classified", "status", "status_group",
    "laps", "race_points", "sprint_points", "total_points", "positions_gained",
    "win", "podium", "dnf",
]

SPRINT_RENAME = {
    "Driver.driverId": "driver_id",
    "Constructor.name": "team",
    "grid": "sprint_grid",
    "position": "sprint_position",
    "positionText": "sprint_position_text",
    "points": "sprint_points",
    "status": "sprint_status",
}

SPRINT_COLUMNS = [
    "season", "round", "driver_id", "team", "sprint_grid", "sprint_position",
    "sprint_position_text", "sprint_points", "sprint_status",
]

SCHEDULE_COLUMNS = ["season", "round", "race_name", "date", "circuit_id", "circuit_name", "country"]


# read all saved raw pages for one season and endpoint
def read_pages(season, name):
    season_dir = Path("data/raw") / str(season)
    paths = sorted(season_dir.glob(f"{name}*.json"))
    if len(paths) == 0:
        raise FileNotFoundError(f"No raw {name} files in {season_dir}, run `python main.py fetch` first")

    pages = []
    for path in paths:
        with open(path, "r", encoding="utf-8") as f:
            pages.append(json.load(f))
    return pages


# flatten every race result page of every season into one table
def build_race_results():
    meta = [
        "season", "round", "raceName", "date",
        ["Circuit", "circuitId"],
        ["Circuit", "circuitName"],
        ["Circuit", "Location", "country"],
        ["Circuit", "Location", "locality"],
    ]
    frames = []
    for season in range(2021, 2027):
        for page in read_pages(season, "results"):
            races = page["MRData"]["RaceTable"]["Races"]
            if len(races) == 0:
                continue
            frames.append(pd.json_normalize(races, record_path="Results", meta=meta))

    df = pd.concat(frames, ignore_index=True)
    df["driver"] = df["Driver.givenName"] + " " + df["Driver.familyName"]
    df = df.rename(columns=RACE_RENAME)

    # types
    df["season"] = df["season"].astype(int)
    df["round"] = df["round"].astype(int)
    df["laps"] = df["laps"].astype(int)
    df["date"] = pd.to_datetime(df["date"])
    df["grid_position"] = pd.to_numeric(df["grid_position"], errors="coerce")
    df["finish_position"] = pd.to_numeric(df["finish_position"], errors="coerce")
    df["race_points"] = pd.to_numeric(df["race_points"], errors="coerce").fillna(0)

    # grid 0 means pit lane start, so there is no real grid slot
    df["pit_lane_start"] = df["grid_position"] == 0
    df.loc[df["pit_lane_start"], "grid_position"] = np.nan

    # exclude disqualified rows
    has_number = df["position_text"].astype(str).str.isdigit()
    is_disqualified = df["status"] == "Disqualified"
    df["classified"] = has_number & ~is_disqualified

    df["status_group"] = make_status_group(df)

    # only count gains for classified drivers started from a real grid slot
    df["positions_gained"] = np.nan
    gain_rows = df["classified"] & ~df["pit_lane_start"]
    df.loc[gain_rows, "positions_gained"] = df.loc[gain_rows, "grid_position"] - df.loc[gain_rows, "finish_position"]

    df["win"] = df["classified"] & (df["finish_position"] == 1)
    df["podium"] = df["classified"] & (df["finish_position"] <= 3)
    df["dnf"] = ~df["classified"]

    return df


# put each raw status into one of five simple groups
def make_status_group(df):
    status = df["status"].astype(str)
    position_text = df["position_text"].astype(str)
    group = pd.Series("", index=df.index)

    is_dsq = (position_text == "D") | (status == "Disqualified")
    group[is_dsq & (group == "")] = "Disqualified"

    is_dns = (position_text == "W") | status.isin(["Did not start", "Withdrew"])
    group[is_dns & (group == "")] = "Did not start"

    is_retired = position_text == "R"
    group[is_retired & (group == "")] = "Retired"

    is_finished = status == "Finished"
    group[is_finished & (group == "")] = "Finished"

    is_lapped = (status == "Lapped") | status.str.startswith("+")
    group[is_lapped & (group == "")] = "Lapped"

    group[group == ""] = "Retired"

    return group


# flatten every sprint result page of every season into one table
def build_sprint_results():
    frames = []
    for season in range(2021, 2027):
        for page in read_pages(season, "sprint"):
            races = page["MRData"]["RaceTable"]["Races"]
            if len(races) == 0:
                continue
            frames.append(pd.json_normalize(races, record_path="SprintResults", meta=["season", "round"]))

    if len(frames) == 0:
        return pd.DataFrame(columns=SPRINT_COLUMNS)

    df = pd.concat(frames, ignore_index=True)
    df = df.rename(columns=SPRINT_RENAME)
    df = df[SPRINT_COLUMNS].copy()

    df["season"] = df["season"].astype(int)
    df["round"] = df["round"].astype(int)
    df["sprint_grid"] = pd.to_numeric(df["sprint_grid"], errors="coerce")
    df["sprint_position"] = pd.to_numeric(df["sprint_position"], errors="coerce")
    df["sprint_points"] = pd.to_numeric(df["sprint_points"], errors="coerce").fillna(0)
    return df


# add sprint points to race results
def merge_sprint_points(race_df, sprint_df):
    keys = ["season", "round", "driver_id"]
    sprint_points = sprint_df[keys + ["sprint_points"]]

    merged = race_df.merge(sprint_points, on=keys, how="left", indicator=True)
    print("race rows matched to a sprint row:")
    print(merged["_merge"].value_counts().to_string())
    merged = merged.drop(columns="_merge")

    merged["sprint_points"] = merged["sprint_points"].fillna(0)
    merged["total_points"] = merged["race_points"] + merged["sprint_points"]

    check = sprint_df.merge(race_df[keys], on=keys, how="left", indicator=True)
    unmatched = check[check["_merge"] == "left_only"].drop(columns="_merge")

    merged = merged[RACE_COLUMNS]
    merged = merged.sort_values(["season", "round", "finish_position"]).reset_index(drop=True)
    return merged, unmatched


# one row per scheduled race, from schedule.json
def build_schedule():
    frames = []
    for season in range(2021, 2027):
        for page in read_pages(season, "schedule"):
            races = page["MRData"]["RaceTable"]["Races"]
            frames.append(pd.json_normalize(races))

    df = pd.concat(frames, ignore_index=True)
    df = df.rename(columns={
        "raceName": "race_name",
        "Circuit.circuitId": "circuit_id",
        "Circuit.circuitName": "circuit_name",
        "Circuit.Location.country": "country",
    })
    df = df[SCHEDULE_COLUMNS].copy()
    df["season"] = df["season"].astype(int)
    df["round"] = df["round"].astype(int)
    df["date"] = pd.to_datetime(df["date"])
    return df


# scheduled vs completed races and whether the season is over
def build_seasons(schedule_df, race_df):
    scheduled = schedule_df.groupby("season").size().rename("scheduled_rounds").reset_index()

    completed = race_df.groupby("season").agg(
        completed_rounds=("round", "nunique"),
        result_rows=("driver_id", "size"),
    ).reset_index()

    seasons = scheduled.merge(completed, on="season", how="left")
    seasons["completed_rounds"] = seasons["completed_rounds"].fillna(0).astype(int)
    seasons["result_rows"] = seasons["result_rows"].fillna(0).astype(int)
    seasons["is_complete"] = seasons["completed_rounds"] == seasons["scheduled_rounds"]
    return seasons


# print data checks and save a per-season summary to results/tables/data_quality.csv
def validate(race_df, sprint_df, unmatched_sprint):
    print()
    print("=== Data validation ===")

    per_season = race_df.groupby("season").agg(
        result_rows=("driver_id", "size"),
        races=("round", "nunique"),
    )
    print("\nrows and races per season:")
    print(per_season.to_string())

    duplicates = race_df.duplicated(subset=["season", "round", "driver_id"])
    print(f"\nduplicate (season, round, driver_id) rows: {duplicates.sum()}")

    field_size = race_df.groupby(["season", "round"]).size().rename("drivers").reset_index()
    season_mode = field_size.groupby("season")["drivers"].agg(lambda s: s.mode()[0])
    field_size["season_mode"] = field_size["season"].map(season_mode)
    unusual = field_size[field_size["drivers"] != field_size["season_mode"]]
    print("\nmost common field size per season:")
    print(season_mode.to_string())
    print("\nraces whose field size differs from the season's usual size:")
    if len(unusual) == 0:
        print("  none")
    else:
        unusual = unusual.merge(race_df[["season", "round", "race_name"]].drop_duplicates(), on=["season", "round"])
        print(unusual.to_string(index=False))

    missing = race_df.isna().sum()
    missing = missing[missing > 0]
    print("\nmissing values per column (only > 0):")
    print(missing.to_string())

    print(f"\nclassified rows: {race_df['classified'].sum()} of {len(race_df)}")
    print(f"pit lane starts: {race_df['pit_lane_start'].sum()}")
    print("\nstatus_group counts (all rows / classified rows):")
    group_counts = race_df.groupby("status_group").agg(
        all_rows=("driver_id", "size"),
        classified_rows=("classified", "sum"),
    )
    group_counts = group_counts.sort_values("all_rows", ascending=False)
    print(group_counts.to_string())

    print("\nraw statuses in each status_group:")
    for group_name, group_rows in race_df.groupby("status_group"):
        status_counts = group_rows["status"].value_counts()
        print(f"  {group_name}:")
        for status, count in status_counts.items():
            print(f"      {status} ({count})")

    print(f"\nsprint rows with no matching race row: {len(unmatched_sprint)}")
    if len(unmatched_sprint) > 0:
        print(unmatched_sprint.to_string(index=False))

    quality = per_season.copy()
    quality["duplicate_rows"] = race_df[duplicates].groupby("season").size()
    quality["unusual_field_size_races"] = unusual.groupby("season").size()
    quality["classified_rows"] = race_df.groupby("season")["classified"].sum()
    quality["pit_lane_starts"] = race_df.groupby("season")["pit_lane_start"].sum()
    quality["sprint_rows"] = sprint_df.groupby("season").size()
    quality["unmatched_sprint_rows"] = unmatched_sprint.groupby("season").size()
    quality = quality.fillna(0).astype(int).reset_index()

    quality.to_csv("results/tables/data_quality.csv", index=False, encoding="utf-8-sig")
    return quality


# process raw JSON data
def run_process():
    race_df = build_race_results()
    sprint_df = build_sprint_results()
    race_df, unmatched_sprint = merge_sprint_points(race_df, sprint_df)
    schedule_df = build_schedule()
    seasons_df = build_seasons(schedule_df, race_df)

    validate(race_df, sprint_df, unmatched_sprint)

    outputs = {
        "race_results.csv": race_df,
        "sprint_results.csv": sprint_df,
        "schedule.csv": schedule_df,
        "seasons.csv": seasons_df,
    }
    print()
    for file_name, df in outputs.items():
        path = "data/processed/" + file_name
        df.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"saved {file_name}: {df.shape[0]} rows x {df.shape[1]} columns")

    print("\nseasons:")
    print(seasons_df.to_string(index=False))

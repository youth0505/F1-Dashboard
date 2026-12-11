# IMPORT PACKAGES
import numpy as np
import pandas as pd


# read the processed race results and seasons tables
def load_processed():
    race_path = "data/processed/race_results.csv"
    seasons_path = "data/processed/seasons.csv"
    try:
        df = pd.read_csv(race_path, encoding="utf-8-sig", parse_dates=["date"])
        seasons = pd.read_csv(seasons_path, encoding="utf-8-sig")
    except FileNotFoundError as err:
        raise FileNotFoundError(f"{err.filename} not found, run `python main.py process` first")
    return df, seasons


# latest season that is already finished
def default_season(seasons):
    complete = seasons[seasons["is_complete"]]
    return int(complete["season"].max())


# season 2026 is still in progress
def season_label(season, seasons):
    row = seasons[seasons["season"] == season].iloc[0]
    if row["is_complete"]:
        return str(season)
    return f"{season} (in progress, {row['completed_rounds']}/{row['scheduled_rounds']} rounds)"


# classified finishes that started from a real grid slot
def classified_sample(df):
    sample = df[df["classified"] & ~df["pit_lane_start"]]
    sample = sample.dropna(subset=["grid_position", "finish_position"])
    return sample


# one row per season with a label
def season_overview(seasons):
    overview = seasons.copy()
    labels = []
    for season in overview["season"]:
        labels.append(season_label(season, seasons))
    overview["label"] = labels
    return overview


# how many results fall in each status group per season
def status_by_season(df):
    return pd.crosstab(df["season"], df["status_group"])


# ---------- Question 1 ----------

# points, wins, podiums, DNFs and finishing stats for every driver in one season
def driver_standings(df, season):
    season_df = df[df["season"] == season]

    standings = season_df.groupby("driver").agg(
        total_points=("total_points", "sum"),
        race_points=("race_points", "sum"),
        sprint_points=("sprint_points", "sum"),
        races=("round", "count"),
        wins=("win", "sum"),
        podiums=("podium", "sum"),
        not_classified=("dnf", "sum"),
    )
    standings = standings.reset_index()

    classified_df = season_df[season_df["classified"]]
    finish_stats = classified_df.groupby("driver").agg(
        avg_finish=("finish_position", "mean"),
        finish_std=("finish_position", "std"),
    )
    finish_stats = finish_stats.reset_index()
    standings = standings.merge(finish_stats, on="driver", how="left")

    teams = season_df.groupby("driver")["team"].unique()
    teams = teams.apply(", ".join).rename("teams").reset_index()
    standings = standings.merge(teams, on="driver", how="left")

    standings["rank"] = standings["total_points"].rank(method="min", ascending=False).astype(int)
    standings = standings.sort_values(["rank", "driver"]).reset_index(drop=True)

    columns = ["rank", "driver", "teams", "total_points", "race_points", "sprint_points",
               "races", "wins", "podiums", "not_classified", "avg_finish", "finish_std"]
    return standings[columns]


# total points, wins and podiums for every team in one season
def team_standings(df, season):
    season_df = df[df["season"] == season]
    teams = season_df.groupby("team").agg(
        total_points=("total_points", "sum"),
        race_points=("race_points", "sum"),
        sprint_points=("sprint_points", "sum"),
        wins=("win", "sum"),
        podiums=("podium", "sum"),
    )
    teams = teams.sort_values("total_points", ascending=False).reset_index()
    teams["rank"] = teams["total_points"].rank(method="min", ascending=False).astype(int)
    return teams[["rank", "team", "total_points", "race_points", "sprint_points", "wins", "podiums"]]


# cumulative points after each round for the top 5 drivers of a season
def points_progression(df, season, top_n=5):
    season_df = df[df["season"] == season]
    per_round = season_df.pivot_table(index="round", columns="driver",
                                      values="total_points", aggfunc="sum")
    per_round = per_round.fillna(0)
    cumulative = per_round.cumsum()

    final_points = cumulative.iloc[-1].sort_values(ascending=False)
    top_drivers = list(final_points.index[:top_n])
    return cumulative[top_drivers]


# best driver-seasons by points per race, compared within each season using a z-score
def season_adjusted_dominance(df, min_races=5, top_n=10):
    per_season = df.groupby(["season", "driver"]).agg(
        total_points=("total_points", "sum"),
        races=("round", "count"),
    )
    per_season = per_season.reset_index()
    per_season["points_per_race"] = per_season["total_points"] / per_season["races"]
    per_season = per_season[per_season["races"] >= min_races].copy()

    per_season["z_score"] = np.nan
    for season in sorted(per_season["season"].unique()):
        in_season = per_season["season"] == season
        x = per_season.loc[in_season, "points_per_race"].to_numpy()
        per_season.loc[in_season, "z_score"] = (x - np.mean(x)) / np.std(x)

    top = per_season.sort_values("z_score", ascending=False).head(top_n)
    return top.reset_index(drop=True)


# ---------- Question 2 ----------

# drivers with the biggest average gains and losses
def gainers_losers(df, season, min_races=10):
    sample = classified_sample(df)
    season_sample = sample[sample["season"] == season]

    by_driver = season_sample.groupby("driver").agg(
        mean_gained=("positions_gained", "mean"),
        median_gained=("positions_gained", "median"),
        total_gained=("positions_gained", "sum"),
        n=("positions_gained", "count"),
    )
    by_driver = by_driver[by_driver["n"] >= min_races].reset_index()

    gainers = by_driver.nlargest(5, "mean_gained").reset_index(drop=True)
    losers = by_driver.nsmallest(5, "mean_gained").reset_index(drop=True)
    return gainers, losers


# average gain and its spread for each group of starting positions
def gain_by_grid_bucket(df, season=None):
    sample = classified_sample(df)
    if season is not None:
        sample = sample[sample["season"] == season]
    sample = sample.copy()

    sample["grid_bucket"] = pd.cut(sample["grid_position"], bins=[0, 3, 10, 15, 30],
                                   labels=["1-3", "4-10", "11-15", "16+"])
    sample["gained_any"] = sample["positions_gained"] > 0

    buckets = sample.groupby("grid_bucket", observed=False).agg(
        mean_gained=("positions_gained", "mean"),
        gained_share=("gained_any", "mean"),
        n=("positions_gained", "count"),
    )

    p25_list = []
    p50_list = []
    p75_list = []
    for bucket in buckets.index:
        values = sample.loc[sample["grid_bucket"] == bucket, "positions_gained"].to_numpy()
        if len(values) == 0:
            p25_list.append(np.nan)
            p50_list.append(np.nan)
            p75_list.append(np.nan)
        else:
            p25_list.append(np.percentile(values, 25))
            p50_list.append(np.percentile(values, 50))
            p75_list.append(np.percentile(values, 75))
    buckets["p25"] = p25_list
    buckets["p50"] = p50_list
    buckets["p75"] = p75_list

    return buckets.reset_index()


# average positions gained for each team in each season
def team_gain_by_season(df):
    sample = classified_sample(df)
    table = sample.pivot_table(index="team", columns="season",
                               values="positions_gained", aggfunc="mean")
    return table


# ---------- Question 3 ----------

# Pearson, Spearman and a straight-line fit between grid and finish
def grid_finish_stats(df, season=None):
    sample = classified_sample(df)
    if season is not None:
        sample = sample[sample["season"] == season]

    n = len(sample)
    if n < 3:
        return {"n": n, "pearson": np.nan, "spearman": np.nan, "slope": np.nan, "intercept": np.nan}

    grid = sample["grid_position"]
    finish = sample["finish_position"]

    pearson = np.corrcoef(grid, finish)[0, 1]
    spearman = np.corrcoef(grid.rank(), finish.rank())[0, 1]
    slope, intercept = np.polyfit(grid, finish, 1)

    return {"n": n, "pearson": pearson, "spearman": spearman, "slope": slope, "intercept": intercept}


# grid/finish correlation for each season
def corr_by_season(df):
    rows = []
    for season in sorted(df["season"].unique()):
        stats = grid_finish_stats(df, season)
        stats["season"] = season
        rows.append(stats)
    table = pd.DataFrame(rows)
    return table[["season", "n", "pearson", "spearman", "slope", "intercept"]]


# circuits where the grid predicts the finish best and worst
def corr_by_circuit(df, min_rows=40):
    sample = classified_sample(df)

    rows = []
    for circuit_id, circuit_rows in sample.groupby("circuit_id"):
        if len(circuit_rows) < min_rows:
            continue
        pearson = np.corrcoef(circuit_rows["grid_position"], circuit_rows["finish_position"])[0, 1]
        rows.append({
            "circuit_id": circuit_id,
            "circuit_name": circuit_rows["circuit_name"].iloc[0],
            "n": len(circuit_rows),
            "pearson": pearson,
        })
    table = pd.DataFrame(rows)

    most_predictable = table.nlargest(5, "pearson").reset_index(drop=True)
    least_predictable = table.nsmallest(5, "pearson").reset_index(drop=True)
    return most_predictable, least_predictable


# average finish and its spread for each starting position 1-20
def finish_by_grid(df, season=None):
    sample = classified_sample(df)
    if season is not None:
        sample = sample[sample["season"] == season]

    max_grid = int(sample["grid_position"].max())
    rows = []
    for grid in range(1, max_grid + 1):
        finishes = sample.loc[sample["grid_position"] == grid, "finish_position"].to_numpy()
        if len(finishes) == 0:
            continue
        rows.append({
            "grid_position": grid,
            "mean_finish": np.mean(finishes),
            "p25": np.percentile(finishes, 25),
            "p75": np.percentile(finishes, 75),
            "n": len(finishes),
        })
    return pd.DataFrame(rows)


# ---------- Main Loop ----------

# run every analysis for one seaso
def run_analysis(season=None):
    df, seasons = load_processed()

    if season is None:
        season = default_season(seasons)
    available = sorted(seasons["season"].tolist())
    if season not in available:
        print(f"Season {season} is not in the data. Available seasons: {available}")
        return None, None

    label = season_label(season, seasons)
    print(f"Analysis for season {label}")

    tables = {}
    tables["overview_seasons"] = season_overview(seasons)
    tables["overview_status_by_season"] = status_by_season(df)

    tables["q1_driver_standings"] = driver_standings(df, season)
    tables["q1_team_standings"] = team_standings(df, season)
    tables["q1_points_progression"] = points_progression(df, season)
    tables["q1_season_adjusted_dominance"] = season_adjusted_dominance(df)

    gainers, losers = gainers_losers(df, season)
    tables["q2_gainers"] = gainers
    tables["q2_losers"] = losers
    tables["q2_gain_by_grid_bucket"] = gain_by_grid_bucket(df)
    tables["q2_team_gain_by_season"] = team_gain_by_season(df)

    season_stats = grid_finish_stats(df, season)
    all_stats = grid_finish_stats(df)
    tables["q3_grid_finish_stats_season"] = pd.DataFrame([season_stats])
    tables["q3_grid_finish_stats_all"] = pd.DataFrame([all_stats])
    tables["q3_corr_by_season"] = corr_by_season(df)
    most, least = corr_by_circuit(df)
    tables["q3_circuits_most_predictable"] = most
    tables["q3_circuits_least_predictable"] = least
    tables["q3_finish_by_grid"] = finish_by_grid(df)

    save_tables(tables)
    print_key_results(tables, label)
    return tables, season


# save every table as results/tables/<key>.csv
def save_tables(tables):
    for key, table in tables.items():
        table = table.round(3)
        keep_index = key in ["overview_status_by_season", "q1_points_progression", "q2_team_gain_by_season"]
        table.to_csv(f"results/tables/{key}.csv", index=keep_index, encoding="utf-8-sig")
    print(f"saved {len(tables)} tables to results/tables/")


# print the headline numbers in the terminal
def print_key_results(tables, label):
    print()
    print(f"Q1 top 5 drivers ({label}):")
    drivers = tables["q1_driver_standings"].head(5)
    print(drivers[["rank", "driver", "teams", "total_points", "sprint_points", "wins", "avg_finish"]].to_string(index=False))

    print(f"\nQ1 top 3 teams ({label}):")
    print(tables["q1_team_standings"].head(3).to_string(index=False))

    print(f"\nQ2 biggest gainers ({label}):")
    print(tables["q2_gainers"].head(3).round(2).to_string(index=False))
    print(f"\nQ2 biggest losers ({label}):")
    print(tables["q2_losers"].head(3).round(2).to_string(index=False))

    print("\nQ3 grid vs finish:")
    season_stats = tables["q3_grid_finish_stats_season"].iloc[0]
    all_stats = tables["q3_grid_finish_stats_all"].iloc[0]
    print(f"  {label}: n={season_stats['n']:.0f}, pearson={season_stats['pearson']:.3f}, "
          f"spearman={season_stats['spearman']:.3f}, slope={season_stats['slope']:.3f}")
    print(f"  all seasons: n={all_stats['n']:.0f}, pearson={all_stats['pearson']:.3f}, "
          f"spearman={all_stats['spearman']:.3f}, slope={all_stats['slope']:.3f}")

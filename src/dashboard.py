# IMPORT PACKAGES
import json

from src import analysis, report

# team colours
TEAM_COLORS = {
    "mercedes": "#00A19B",
    "red_bull": "#3671C6",
    "ferrari": "#E8002D",
    "mclaren": "#FF8000",
    "alpine": "#FF87BC",
    "aston_martin": "#229971",
    "williams": "#1868DB",
    "haas": "#9C9FA2",
    "alphatauri": "#5E8FAA",
    "rb": "#6692FF",
    "alfa": "#A42134",
    "sauber": "#52E252",
    "audi": "#B5A300",
    "cadillac": "#7B61D9",
}


# list of dicts that json can write
def records(df):
    return json.loads(df.to_json(orient="records", date_format="iso"))


# driver summary for one season
def driver_table(season_df):
    table = season_df.groupby(["driver_id", "driver"]).agg(
        total_points=("total_points", "sum"),
        sprint_points=("sprint_points", "sum"),
        races=("round", "count"),
        wins=("win", "sum"),
        podiums=("podium", "sum"),
        dnfs=("dnf", "sum"),
    )
    table = table.reset_index()

    classified = season_df[season_df["classified"]]
    avg_finish = classified.groupby("driver_id")["finish_position"].mean().rename("avg_finish")
    table = table.merge(avg_finish, on="driver_id", how="left")

    sample = analysis.classified_sample(season_df)
    avg_gained = sample.groupby("driver_id")["positions_gained"].mean().rename("avg_gained")
    table = table.merge(avg_gained, on="driver_id", how="left")

    last_team = season_df.sort_values("round").groupby("driver_id")[["team_id", "team"]].last()
    table = table.merge(last_team, on="driver_id", how="left")

    table["rank"] = table["total_points"].rank(method="min", ascending=False).astype(int)
    table = table.sort_values(["rank", "driver"])
    return table


# team summary for one season
def team_table(season_df):
    table = season_df.groupby(["team_id", "team"]).agg(
        total_points=("total_points", "sum"),
        sprint_points=("sprint_points", "sum"),
        wins=("win", "sum"),
        podiums=("podium", "sum"),
        dnfs=("dnf", "sum"),
    )
    table = table.reset_index()
    table["rank"] = table["total_points"].rank(method="min", ascending=False).astype(int)
    table = table.sort_values("rank")
    return table


# everything the page shows for one season
def season_data(df, seasons, season):
    season_df = df[df["season"] == season]

    races = season_df.groupby("round")["race_name"].first().reset_index()

    columns = ["round", "driver_id", "team_id", "grid_position", "finish_position",
               "position_text", "classified", "status", "total_points"]
    results = season_df.sort_values(["round", "finish_position"])[columns]

    return {
        "label": analysis.season_label(season, seasons),
        "races": records(races),
        "drivers": records(driver_table(season_df)),
        "teams": records(team_table(season_df)),
        "results": records(results),
    }


# collect the data, put it into the template and write results/dashboard.html
def build_dashboard():
    df, seasons = analysis.load_processed()

    by_season = {}
    for season in seasons["season"]:
        by_season[str(season)] = season_data(df, seasons, season)

    data = {
        "default_season": analysis.default_season(seasons),
        "seasons": [int(season) for season in seasons["season"]],
        "access_date": report.access_dates(),
        "team_colors": TEAM_COLORS,
        "by_season": by_season,
    }

    data_text = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")

    with open("src/dashboard_template.html", "r", encoding="utf-8") as f:
        template = f.read()
    page = template.replace("__DASHBOARD_DATA__", data_text)

    with open("results/dashboard.html", "w", encoding="utf-8") as f:
        f.write(page)
    print("dashboard written to results/dashboard.html")

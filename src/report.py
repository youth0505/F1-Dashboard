# IMPORT PACKAGES
import html
import pandas as pd

from src import analysis, fetch, visualize

CSS = """
body { font-family: Arial, sans-serif; max-width: 1100px; margin: 0 auto; padding: 0 16px 40px; color: #222; }
header { border-bottom: 4px solid #E10600; padding: 20px 0 12px; margin-bottom: 16px; }
h1 { margin: 0 0 6px; }
.small { color: #666; font-size: 14px; }
a { color: #B00500; }
h2 { margin: 32px 0 8px; padding-bottom: 4px; border-bottom: 1px solid #ddd; }
h3 { margin: 20px 0 6px; }
ul { padding-left: 20px; }
li { margin: 4px 0; }
table { border-collapse: collapse; margin: 8px 0; font-size: 13px; }
th, td { border: 1px solid #ccc; padding: 4px 8px; text-align: right; }
th { background: #F0F0F3; }
tr:nth-child(even) td { background: #FAFAFB; }
img { max-width: 100%; }
"""

# only rank drivers by average finish if they raced at least this often 10 times
MIN_RACES_FOR_AVG_FINISH = 10


# one <h2> section with its body
def section(title, body):
    return f"<h2>{html.escape(title)}</h2>\n{body}\n"


# an <h3> sub-heading
def subheading(text):
    return f"<h3>{html.escape(text)}</h3>\n"


# an image tag pointing into results/figures
def img(file_name):
    return f'<p><img src="figures/{file_name}" alt="{file_name}"></p>\n'


# a list of sentences as a bullet list
def bullet_list(sentences):
    items = ""
    for sentence in sentences:
        items += f"<li>{html.escape(sentence)}</li>\n"
    return f"<ul>\n{items}</ul>\n"


# a DataFrame as an HTML table
def table(df, percent_columns=None, keep_index=False):
    shown = df.copy()
    if keep_index:
        shown = shown.reset_index()
    shown.columns.name = None
    shown = shown.round(2)
    if percent_columns is not None:
        for column in percent_columns:
            shown[column] = (shown[column] * 100).round(1).astype(str) + "%"
    return shown.to_html(index=False, na_rep="-") + "\n"


# first and last access dates from the manifest
def access_dates():
    manifest = fetch.load_manifest()
    dates = []
    for season_info in manifest.values():
        for endpoint_info in season_info.values():
            dates.append(endpoint_info["fetched_at"][:10])
    if len(dates) == 0:
        return "unknown (no manifest found)"
    first = min(dates)
    last = max(dates)
    if first == last:
        return first
    return f"{first} to {last}"


# "strong", "moderate" or "weak" for a correlation value
def strength_word(r):
    if r >= 0.7:
        return "strong"
    if r >= 0.4:
        return "moderate"
    return "weak"


# Question 1 answers
def q1_sentences(tables, label):
    drivers = tables["q1_driver_standings"]
    teams = tables["q1_team_standings"]

    leader = drivers.iloc[0]
    regular = drivers[drivers["races"] >= MIN_RACES_FOR_AVG_FINISH]
    best_finish = regular.sort_values("avg_finish").iloc[0]
    top_team = teams.iloc[0]

    return [
        f"In {label}, {leader['driver']} ({leader['teams']}) scored the most points: "
        f"{leader['total_points']:g}, including {leader['sprint_points']:g} sprint points.",
        f"Among drivers with at least {MIN_RACES_FOR_AVG_FINISH} races, {best_finish['driver']} had the best "
        f"average classified finish ({best_finish['avg_finish']:.2f}).",
        f"{top_team['team']} was the top team with {top_team['total_points']:g} points "
        f"and {top_team['wins']} wins.",
    ]


# Question 2 answers
def q2_sentences(tables, label, all_text):
    gainer = tables["q2_gainers"].iloc[0]
    loser = tables["q2_losers"].iloc[0]
    buckets = tables["q2_gain_by_grid_bucket"]
    front = buckets.iloc[0]
    back = buckets.iloc[-1]

    if front["mean_gained"] <= 0 and back["mean_gained"] > 0:
        ceiling = (f"Drivers starting {front['grid_bucket']} have little room to move up, so on average "
                   f"they lose places, while those starting {back['grid_bucket']} mostly gain.")
    else:
        ceiling = (f"The gap between the {front['grid_bucket']} and {back['grid_bucket']} groups is "
                   f"{back['mean_gained'] - front['mean_gained']:.2f} places on average.")

    return [
        f"In {label}, {gainer['driver']} gained the most places on average "
        f"({gainer['mean_gained']:+.2f} per race over {gainer['n']} classified finishes), while "
        f"{loser['driver']} lost the most ({loser['mean_gained']:+.2f} over {loser['n']}).",
        f"Across {all_text}, drivers starting {front['grid_bucket']} averaged {front['mean_gained']:+.2f} places "
        f"and only {front['gained_share']:.0%} gained any, while drivers starting {back['grid_bucket']} averaged "
        f"{back['mean_gained']:+.2f} places ({back['gained_share']:.0%} gained).",
        ceiling,
    ]


# Question 3 answers
def q3_sentences(tables, label, all_text):
    stats = tables["q3_grid_finish_stats_season"].iloc[0]
    most = tables["q3_circuits_most_predictable"].iloc[0]
    least = tables["q3_circuits_least_predictable"].iloc[0]

    return [
        f"In {label}, Pearson r = {stats['pearson']:.3f} and Spearman = {stats['spearman']:.3f} "
        f"(n = {stats['n']:.0f}), a {strength_word(stats['spearman'])} link between grid and finish.",
        f"The fitted slope is {stats['slope']:.2f}: each grid place further back costs about "
        f"{stats['slope']:.2f} finishing places on average.",
        f"Across {all_text}, {most['circuit_name']} was the most predictable circuit (r = {most['pearson']:.3f}) "
        f"and {least['circuit_name']} the least (r = {least['pearson']:.3f}).",
    ]


# Notes
def notes(df, seasons):
    pit_lane_starts = int(df["pit_lane_start"].sum())
    disqualified = int((df["status_group"] == "Disqualified").sum())

    lines = [
        "Points are race points plus sprint points (total_points = race_points + sprint_points).",
        "Q2 and Q3 only use classified finishers (numeric position, not disqualified) and leave out "
        f"pit lane starts ({pit_lane_starts} in total; their points still count in Q1). "
        f"Disqualified results ({disqualified} in total) are never classified.",
        "positions_gained = grid position - finish position, so a positive value means the driver moved up.",
        "Spearman correlation is the Pearson correlation of the ranks. Grid and finish are positions "
        "(rankings), so Spearman is a natural fit; Pearson is shown for comparison.",
        "From 2023 the API mostly reports retirements as just \"Retired\", so all retirements are grouped "
        "together in the status table.",
    ]
    for _, row in seasons.iterrows():
        if not row["is_complete"]:
            lines.append(f"The {row['season']} season is still in progress "
                         f"({row['completed_rounds']}/{row['scheduled_rounds']} rounds).")
    return lines


# run the analysis, draw all charts and write results/report.html
def build_report(season=None):
    tables, season = analysis.run_analysis(season)
    if tables is None:
        return

    df, seasons = analysis.load_processed()
    label = analysis.season_label(season, seasons)
    first_season = seasons["season"].min()
    last_season = seasons["season"].max()
    all_label = f"All seasons {first_season}–{last_season}"
    all_text = f"all seasons ({first_season}–{last_season})"

    sample = analysis.classified_sample(df)
    season_sample = sample[sample["season"] == season]

    print("drawing figures ...")
    figures = {}
    figures["q1_driver_points"] = visualize.plot_driver_points(tables["q1_driver_standings"], label)
    figures["q1_points_progression"] = visualize.plot_points_progression(tables["q1_points_progression"], label)
    figures["q1_team_points"] = visualize.plot_team_points(tables["q1_team_standings"], label)
    figures["q2_gainers_losers"] = visualize.plot_gainers_losers(tables["q2_gainers"], tables["q2_losers"], label)
    figures["q2_gain_by_bucket"] = visualize.plot_gain_by_bucket(tables["q2_gain_by_grid_bucket"], all_label)
    season_stats = tables["q3_grid_finish_stats_season"].iloc[0]
    figures["q3_grid_vs_finish"] = visualize.plot_grid_vs_finish(season_sample, season_stats, label)
    figures["q3_corr_by_season"] = visualize.plot_corr_by_season(tables["q3_corr_by_season"], all_label)
    figures["q3_finish_by_grid"] = visualize.plot_finish_by_grid(tables["q3_finish_by_grid"], all_label)

    # data overview
    overview_body = subheading("Seasons")
    overview_body += table(tables["overview_seasons"])
    overview_body += subheading("Result status by season (number of results)")
    overview_body += table(tables["overview_status_by_season"], keep_index=True)

    # Q1
    q1_body = bullet_list(q1_sentences(tables, label))
    q1_body += subheading(f"Driver standings - {label}")
    q1_body += table(tables["q1_driver_standings"])
    q1_body += img(figures["q1_driver_points"])
    q1_body += img(figures["q1_points_progression"])
    q1_body += subheading(f"Team standings - {label}")
    q1_body += table(tables["q1_team_standings"])
    q1_body += img(figures["q1_team_points"])
    q1_body += subheading(f"Most dominant driver-seasons ({all_label}, points per race z-score within each season)")
    q1_body += table(tables["q1_season_adjusted_dominance"])

    # Q2
    q2_body = bullet_list(q2_sentences(tables, label, all_text))
    q2_body += subheading(f"Biggest gainers - {label}")
    q2_body += table(tables["q2_gainers"])
    q2_body += subheading(f"Biggest losers - {label}")
    q2_body += table(tables["q2_losers"])
    q2_body += img(figures["q2_gainers_losers"])
    q2_body += subheading(f"Positions gained by grid group - {all_label}")
    q2_body += table(tables["q2_gain_by_grid_bucket"], percent_columns=["gained_share"])
    q2_body += img(figures["q2_gain_by_bucket"])
    q2_body += subheading(f"Average positions gained by team and season - {all_label}")
    q2_body += table(tables["q2_team_gain_by_season"], keep_index=True)

    # Q3
    stats_table = tables["q3_grid_finish_stats_season"].copy()
    stats_table.insert(0, "sample", label)
    all_stats_table = tables["q3_grid_finish_stats_all"].copy()
    all_stats_table.insert(0, "sample", all_label)
    both_stats = pd.concat([stats_table, all_stats_table], ignore_index=True)

    q3_body = bullet_list(q3_sentences(tables, label, all_text))
    q3_body += subheading("Grid vs finish statistics")
    q3_body += table(both_stats)
    q3_body += img(figures["q3_grid_vs_finish"])
    q3_body += subheading(f"Correlation by season - {all_label}")
    q3_body += table(tables["q3_corr_by_season"])
    q3_body += img(figures["q3_corr_by_season"])
    q3_body += subheading(f"Most predictable circuits - {all_label}")
    q3_body += table(tables["q3_circuits_most_predictable"])
    q3_body += subheading(f"Least predictable circuits - {all_label}")
    q3_body += table(tables["q3_circuits_least_predictable"])
    q3_body += subheading(f"Finish position by grid slot - {all_label}")
    q3_body += img(figures["q3_finish_by_grid"])

    page = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>F1 Race Results Report - {html.escape(label)}</title>
<style>{CSS}</style>
</head>
<body>
<header>
<h1>Formula 1 Race Results Report ({first_season}–{last_season})</h1>
<div class="small">To explore any season, driver or team, open the <a href="dashboard.html">interactive dashboard</a>.</div>
</header>
"""
    page += section("Data overview", overview_body)
    page += section("Q1. Which drivers have the highest total points and best average finishing positions "
                    "in a selected season? Which constructors have the highest total points?", q1_body)
    page += section("Q2. Which drivers gain or lose the most positions from the starting grid "
                    "to the classified finish?", q2_body)
    page += section("Q3. Among classified finishers, how strongly are grid position and "
                    "finishing position related?", q3_body)
    page += section("Notes", bullet_list(notes(df, seasons)))
    page += "</body>\n</html>\n"

    report_path = "results/report.html"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"report written to {report_path}")

# IMPORT PACKAGES
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


# save the current figure into results/figures and close it
def save_figure(file_name):
    plt.tight_layout()
    plt.savefig("results/figures/" + file_name, dpi=120)
    plt.close()
    return file_name


# top 10 drivers' points, race and sprint stacked, as horizontal bars
def plot_driver_points(standings, label):
    top = standings.head(10)
    top = top.iloc[::-1]

    plt.figure(figsize=(9, 5))
    plt.barh(top["driver"], top["race_points"], label="Race points")
    plt.barh(top["driver"], top["sprint_points"], left=top["race_points"], label="Sprint points")
    plt.xlabel("Points")
    plt.ylabel("Driver")
    plt.title(f"Top 10 drivers by total points - {label}")
    plt.legend()
    return save_figure("q1_driver_points.png")


# cumulative points after each round for the top drivers
def plot_points_progression(progression, label):
    plt.figure(figsize=(9, 5))
    for driver in progression.columns:
        plt.plot(progression.index, progression[driver], marker="o", markersize=3, label=driver)
    plt.xlabel("Round")
    plt.ylabel("Cumulative points")
    plt.title(f"Points progression of the top 5 drivers - {label}")
    plt.legend()
    return save_figure("q1_points_progression.png")


# total points for every team as horizontal bars
def plot_team_points(teams, label):
    ordered = teams.iloc[::-1]

    plt.figure(figsize=(9, 5))
    plt.barh(ordered["team"], ordered["total_points"])
    plt.xlabel("Total points (race + sprint)")
    plt.ylabel("Team")
    plt.title(f"Team points - {label}")
    return save_figure("q1_team_points.png")


# biggest average gainers and losers in one horizontal bar chart
def plot_gainers_losers(gainers, losers, label):
    losers_sorted = losers.sort_values("mean_gained")
    gainers_sorted = gainers.sort_values("mean_gained")
    drivers = list(losers_sorted["driver"]) + list(gainers_sorted["driver"])
    values = list(losers_sorted["mean_gained"]) + list(gainers_sorted["mean_gained"])
    colors = ["tab:red"] * len(losers_sorted) + ["tab:green"] * len(gainers_sorted)

    plt.figure(figsize=(9, 5))
    plt.barh(drivers, values, color=colors)
    plt.axvline(0, color="black", linewidth=0.8)
    plt.xlabel("Average positions gained (grid - finish)")
    plt.ylabel("Driver")
    plt.title(f"Biggest gainers and losers - {label}")
    return save_figure("q2_gainers_losers.png")


# average positions gained for each grid bucket
def plot_gain_by_bucket(buckets, label):
    plt.figure(figsize=(7, 4.5))
    plt.bar(buckets["grid_bucket"].astype(str), buckets["mean_gained"])
    plt.axhline(0, color="black", linewidth=0.8)
    plt.xlabel("Starting grid position")
    plt.ylabel("Average positions gained")
    plt.title(f"Average positions gained by grid group - {label}")
    return save_figure("q2_gain_by_bucket.png")


# scatter of grid vs finish with a little jitter with the fitted line
def plot_grid_vs_finish(sample, stats, label):
    np.random.seed(0)
    jitter_x = np.random.uniform(-0.25, 0.25, len(sample))
    jitter_y = np.random.uniform(-0.25, 0.25, len(sample))
    x = sample["grid_position"].to_numpy() + jitter_x
    y = sample["finish_position"].to_numpy() + jitter_y

    line_x = np.array([1, sample["grid_position"].max()])
    line_y = stats["slope"] * line_x + stats["intercept"]

    plt.figure(figsize=(7, 6))
    plt.scatter(x, y, alpha=0.3, s=15)
    plt.plot(line_x, line_y, color="tab:red",
             label=f"fit: finish = {stats['slope']:.2f} x grid + {stats['intercept']:.2f}")
    plt.xlabel("Grid position")
    plt.ylabel("Finish position")
    plt.title(f"Grid vs finish (classified) - {label}\nPearson r = {stats['pearson']:.3f}, n = {stats['n']:.0f}")
    plt.legend()
    return save_figure("q3_grid_vs_finish.png")


# Pearson and Spearman for each season as two lines
def plot_corr_by_season(corr_table, label):
    plt.figure(figsize=(7, 4.5))
    plt.plot(corr_table["season"], corr_table["pearson"], marker="o", label="Pearson")
    plt.plot(corr_table["season"], corr_table["spearman"], marker="s", label="Spearman")
    plt.xticks(corr_table["season"])
    plt.xlabel("Season")
    plt.ylabel("Correlation (grid vs finish)")
    plt.ylim(0, 1)
    plt.title(f"Grid vs finish correlation by season - {label}")
    plt.legend()
    return save_figure("q3_corr_by_season.png")


# average finish for each grid slot with the p25-p75 band
def plot_finish_by_grid(finish_table, label):
    grid = finish_table["grid_position"]

    plt.figure(figsize=(7, 5))
    plt.fill_between(grid, finish_table["p25"], finish_table["p75"], alpha=0.3, label="p25 - p75")
    plt.plot(grid, finish_table["mean_finish"], marker="o", label="Average finish")
    plt.plot(grid, grid, linestyle="--", color="gray", label="finish = grid")
    plt.xticks(grid)
    plt.xlabel("Grid position")
    plt.ylabel("Finish position")
    plt.title(f"Finish position by grid slot - {label}")
    plt.legend()
    return save_figure("q3_finish_by_grid.png")

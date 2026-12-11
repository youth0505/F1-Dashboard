# IMPORT PACKAGES
import os
import sys

from src import analysis, dashboard, fetch, process, report

USAGE = """Usage:
  python main.py fetch [--refresh]
  python main.py process
  python main.py analyze [season]
  python main.py report [season]
  python main.py dashboard
  python main.py all [season]"""


# print the usage message
def print_usage():
    print(USAGE)


# read the optional season argument, returns None if missing, -1 if invalid
def read_season(args):
    if len(args) < 3:
        return None
    try:
        return int(args[2])
    except ValueError:
        print(f"Season must be a year like 2025, got: {args[2]}")
        return -1


# make sure the data and result folders exist
def make_folders():
    for folder in ["data/raw", "data/processed", "results/figures", "results/tables"]:
        os.makedirs(folder, exist_ok=True)


# Entry of the app
def main():
    make_folders()
    args = sys.argv
    if len(args) < 2:
        print_usage()
        return

    command = args[1]

    if command == "fetch":
        fetch.fetch_all(refresh="--refresh" in args)
    elif command == "process":
        process.run_process()
    elif command == "dashboard":
        dashboard.build_dashboard()
    elif command in ["analyze", "report", "all"]:
        season = read_season(args)
        if season == -1:
            print_usage()
            return
        if command == "analyze":
            analysis.run_analysis(season)
        elif command == "report":
            report.build_report(season)
        else:
            fetch.fetch_all()
            process.run_process()
            analysis.run_analysis(season)
            report.build_report(season)
            dashboard.build_dashboard()
    else:
        print(f"Unknown command: {command}")
        print_usage()


if __name__ == "__main__":
    main()

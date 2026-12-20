"""
fileio.py - Reading and writing text files (Modules 1-2).

Import: a text file with one title per line, like
    Attack on Titan (2013)
    Frieren
    # lines that start with # are comments and are skipped

Export: the watchlist as a CSV file and as a text file in the same format
the import uses, so an export can be imported again.
"""

import csv

from utils import parse_title_and_year

CSV_FIELDS = ["title", "kind", "year", "status", "rating", "episodes",
              "episodes_watched", "studio", "score", "genres"]


def read_import_file(path):
    """
    Return (titles, problems).
      titles   = list of (title, year) tuples
      problems = list of messages about lines that couldn't be read
    Raises FileNotFoundError if the file doesn't exist.
    """
    titles, problems = [], []
    seen = set()
    with open(path, encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                title, year = parse_title_and_year(line)
            except ValueError as err:
                problems.append(f"Line {line_number}: {err}")
                continue
            if title.lower() in seen:
                problems.append(f"Line {line_number}: '{title}' is listed twice, skipped.")
                continue
            seen.add(title.lower())
            titles.append((title, year))
    return titles, problems


def export_csv(watchlist, path):
    """Write the whole watchlist to a CSV file."""
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for show in watchlist:
            row = show.to_dict()
            row["genres"] = ", ".join(row["genres"])
            writer.writerow({field: row.get(field) for field in CSV_FIELDS})
    return path


def export_titles(watchlist, path):
    """Write one 'Title (Year)' per line, the same format the import reads."""
    with open(path, "w", encoding="utf-8") as file:
        file.write("# Anime Tracker export - can be imported again\n")
        for show in watchlist:
            year = f" ({show.year})" if show.year else ""
            file.write(f"{show.title}{year}\n")
    return path

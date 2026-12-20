"""
analysis.py - Stats and charts about the watchlist.

Module 10 (data analysis): pandas for averages and group-by, matplotlib for
charts saved as image files.
"""

import os

import matplotlib
matplotlib.use("Agg")           # draw to files, no window needed
import matplotlib.pyplot as plt
import pandas as pd

CHART_DIR = "charts"


def to_dataframe(watchlist):
    """One row per show."""
    return pd.DataFrame([show.to_dict() for show in watchlist])


def genre_dataframe(watchlist):
    """One row per (show, genre), so we can group by genre."""
    df = to_dataframe(watchlist)
    if df.empty:
        return df
    df = df.explode("genres").rename(columns={"genres": "genre"})
    return df.dropna(subset=["genre"])


def compute_stats(watchlist):
    """A dictionary of summary numbers about the watchlist."""
    df = to_dataframe(watchlist)
    if df.empty:
        return {"count": 0}

    rated = df.dropna(subset=["rating"])
    genres = genre_dataframe(watchlist)
    started = df[df["status"].isin(["Watching", "Completed", "Dropped"])]

    # Most-watched studio = the studio with the most episodes watched
    studio_eps = (started[started["studio"] != "Unknown"]
                  .groupby("studio")["episodes_watched"].sum()
                  .sort_values(ascending=False))
    most_watched_studio = studio_eps.index[0] if not studio_eps.empty else None

    minutes_watched = sum(show.watched_episodes() * (show.minutes or 0)
                          for show in watchlist)

    return {
        "count": len(df),
        "status_counts": df["status"].value_counts().to_dict(),
        "average_rating": round(rated["rating"].mean(), 2) if not rated.empty else None,
        "top_genres": genres["genre"].value_counts().head(5).to_dict() if not genres.empty else {},
        "rating_by_genre": average_rating_by(genres, "genre"),
        "rating_by_studio": average_rating_by(df, "studio"),
        "most_watched_studio": most_watched_studio,
        "episodes_watched": int(df["episodes_watched"].sum()),
        "hours_watched": round(minutes_watched / 60, 1),
    }


def average_rating_by(df, column):
    """{value: average rating} for a column, highest first. Unrated rows skipped."""
    if df.empty:
        return {}
    rated = df.dropna(subset=["rating"])
    if rated.empty:
        return {}
    averages = rated.groupby(column)["rating"].mean().round(2)
    return averages.sort_values(ascending=False).to_dict()


def chart_ratings_by_genre(watchlist, folder=CHART_DIR):
    """Bar chart of the average rating per genre. Returns the file path."""
    averages = average_rating_by(genre_dataframe(watchlist), "genre")
    if not averages:
        raise ValueError("Rate some shows first to make the genre chart.")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "ratings_by_genre.png")

    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(list(averages.keys())[::-1], list(averages.values())[::-1], color="#4C72B0")
    ax.set_xlim(0, 10)
    ax.set_xlabel("Your average rating")
    ax.set_title("Average rating by genre")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path


def chart_shows_per_season(watchlist, folder=CHART_DIR):
    """Bar chart of how many shows came from each season. Returns the path."""
    df = to_dataframe(watchlist)
    if df.empty:
        raise ValueError("Your watchlist is empty, so there's nothing to chart.")
    df = df[df["season"] != "Unknown"].copy()
    if df.empty:
        raise ValueError("None of your shows have season information.")
    # Put seasons in calendar order inside each year (Winter, Spring, ...)
    season_order = {"Winter": 0, "Spring": 1, "Summer": 2, "Fall": 3}
    df["order"] = df["season"].str.split().str[0].map(season_order).fillna(4)
    counts = df.groupby(["year", "order", "season"]).size()
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "shows_per_season.png")

    labels = [season for (_, _, season) in counts.index]
    fig, ax = plt.subplots(figsize=(max(6, len(labels) * 0.7), 5))
    ax.bar(labels, counts.values, color="#DD8452")
    ax.set_ylabel("Number of shows")
    ax.set_title("Shows per season")
    ax.yaxis.get_major_locator().set_params(integer=True)
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right")
    fig.tight_layout()
    fig.savefig(path, dpi=120)
    plt.close(fig)
    return path

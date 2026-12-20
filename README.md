# Anime Tracker and Recommender

A command-line program to keep an anime watchlist, rate shows, see stats and
charts about your taste, and get recommendations based on the genres you rate
highest.

## Setup

```
pip install -r requirements.txt
python main.py
```

Optional: `python main.py --db other.db` uses a different database file.

## Running the tests

```
python -m pytest -v
```

The tests never use the internet. They feed in fake API data and fake web pages.

## Files

| File | What it does | Course modules |
|---|---|---|
| `main.py` | The menu, user input and error messages | 1-2 |
| `models.py` | `Show` → `Anime` → `Series` / `Movie` classes | 4, 7 |
| `utils.py` | Regular expressions to parse and validate input | 8 |
| `database.py` | SQLite tables and INSERT/SELECT/UPDATE/DELETE/JOIN | 11 |
| `api.py` | AniList API (requests + JSON; switched from Jikan after Jikan went offline) and the MyAnimeList seasonal scraper (BeautifulSoup) | 12, 13 |
| `analysis.py` | pandas stats and matplotlib charts | 10 |
| `recommender.py` | Recommendation logic (dicts, sets, tuples, comprehensions, `sorted(key=)`) | 5-6 |
| `fileio.py` | Import titles from a text file; export to CSV and text | 1-2 |
| `tests/` | pytest scripts | 3 |
| `sample_import.txt` | Example file for the import feature | |

Module 9 (Git and modules): the code is split into the modules above and kept in a Git repository.

## Menu options

1. Search and add a show (AniList API)
2. Add a show by hand (works without internet)
3. Update a show's status, rating or episode progress
4. Remove a show
5. View the watchlist sorted by rating, status or title
6. Stats: average rating, top genres, most-watched studio, episodes and hours watched
7. Top 5 recommendations
8. Save charts to the `charts/` folder
9. Import titles from a text file (one per line, like `Attack on Titan (2013)`)
10. Export the watchlist to CSV and to a text file you can import again
11. Browse this season's anime (scraped from MyAnimeList, with AniList as a backup)

## How recommendations work

1. For each genre, find your average rating of the shows in that genre.
2. A candidate show's genre fit is the average of those numbers over its
   genres. A genre you haven't rated counts as 0.
3. Score = 80% genre fit + 20% MyAnimeList score.
4. Shows already in your list are skipped. The top 5 are shown.

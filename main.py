"""
main.py - The menu the user interacts with. Run it with:

    python main.py

Every action is its own function. All user input goes through ask(), which
keeps asking until the answer is valid, so bad input never crashes the program.
"""

import argparse
import sqlite3
import time

import analysis
import api
import fileio
import recommender
from database import DEFAULT_DB, DuplicateShowError, ShowNotFoundError, WatchlistDB
from models import VALID_STATUSES, make_anime
from utils import (clean_title, normalize_key, parse_menu_choice,
                   parse_positive_int, parse_status, parse_title_and_year,
                   validate_rating)

MENU = """
=============== ANIME TRACKER ===============
  1. Search and add a show
  2. Add a show by hand (no internet needed)
  3. Update a show (status, rating, progress)
  4. Remove a show
  5. View watchlist
  6. Stats
  7. Recommendations
  8. Make charts
  9. Import titles from a text file
 10. Export watchlist
 11. Browse this season's anime
  0. Quit
============================================="""

LINE = "-" * 78


# ------------------------------------------------------------ input helpers --
def ask(prompt, parser=str, allow_blank=False):
    """
    Keep asking until parser(answer) works.
    If allow_blank is True, an empty answer returns None.
    """
    while True:
        answer = input(prompt).strip()
        if answer == "" and allow_blank:
            return None
        try:
            return parser(answer)
        except ValueError as err:
            print(f"  ! {err}")


def yes_no(prompt):
    return ask(f"{prompt} (y/n): ", _parse_yes_no)


def _parse_yes_no(text):
    text = text.lower()
    if text in ("y", "yes"):
        return True
    if text in ("n", "no"):
        return False
    raise ValueError("Please type y or n.")


def choose(items, label=str):
    """Show a numbered list and return the chosen item (None for 0 = cancel)."""
    for number, item in enumerate(items, start=1):
        print(f"  {number}. {label(item)}")
    print("  0. Cancel")
    choice = ask("Choose a number: ", lambda a: parse_menu_choice(a, 0, len(items)))
    return None if choice == 0 else items[choice - 1]


def pick_show(db):
    """Let the user pick a show from their watchlist, by number or by name."""
    watchlist = db.get_watchlist()
    if not watchlist:
        print("  Your watchlist is empty. Add a show first (option 1 or 2).")
        return None
    for number, show in enumerate(watchlist, start=1):
        print(f"  {number:>3}. {show.title}")
    while True:
        answer = input("Number or part of the title (blank to cancel): ").strip()
        if not answer:
            return None
        if answer.isdigit():
            number = int(answer)
            if 1 <= number <= len(watchlist):
                return watchlist[number - 1]
            print(f"  ! Please enter a number from 1 to {len(watchlist)}.")
            continue
        matches = [s for s in watchlist if answer.lower() in s.title.lower()]
        if len(matches) == 1:
            return matches[0]
        if not matches:
            print(f"  ! No show in your watchlist matches '{answer}'.")
        else:
            print(f"  ! '{answer}' matches {len(matches)} shows. Pick one:")
            return choose(matches, lambda s: s.title)


def ask_entry_details(anime):
    """Ask for status, rating and progress, and set them on the anime."""
    print("Status: 1. Watching  2. Completed  3. Plan to Watch  4. Dropped")
    anime.status = ask("Status: ", parse_status)
    if anime.status == "Plan to Watch":
        return
    anime.rating = ask("Your rating 1-10 (blank to skip): ", validate_rating, allow_blank=True)
    if anime.status in ("Watching", "Dropped") and anime.kind != "Movie":
        anime.episodes_watched = ask_progress(anime) or 0


def ask_progress(anime):
    total = anime.episode_count()
    limit = f" of {total}" if total else ""

    def parser(text):
        value = parse_positive_int(text, allow_blank=False)
        if total and value > total:
            raise ValueError(f"This show only has {total} episodes.")
        return value

    return ask(f"Episodes watched{limit} (blank to skip): ", parser, allow_blank=True)


def save(db, anime):
    try:
        db.add_show(anime)
        print(f"  Added: {anime}")
    except DuplicateShowError as err:
        print(f"  ! {err}")


# ------------------------------------------------------------------ actions --
def search_and_add(db):
    title, year = ask("Show title (you can add a year, e.g. 'Attack on Titan (2013)'): ",
                      parse_title_and_year)
    print(f"  Searching for '{title}'...")
    try:
        results = api.search_anime(title)
    except api.APIError as err:
        print(f"  ! {err}")
        if yes_no("Add it by hand instead?"):
            add_manually(db, title)
        return

    if year:  # put shows from the requested year first
        results = sorted(results, key=lambda a: a.year != year)
    if not results:
        print(f"  ! No shows found for '{title}'. Check the spelling and try again.")
        if yes_no("Add it by hand instead?"):
            add_manually(db, title)
        return

    anime = choose(results)
    if anime is None:
        return
    if db.contains(anime.title, anime.mal_id):
        print(f"  ! '{anime.title}' is already in your watchlist.")
        return
    ask_entry_details(anime)
    save(db, anime)


def add_manually(db, title=None):
    if title is None:
        title, _ = ask("Title: ", parse_title_and_year)
    print("Type: 1. Series  2. Movie")
    kind = "Movie" if ask("Type: ", lambda a: parse_menu_choice(a, 1, 2)) == 2 else "TV"
    genres_text = input("Genres, separated by commas (e.g. Action, Drama): ")
    genres = sorted({clean_title(g).title() for g in genres_text.split(",") if clean_title(g)})
    studio = clean_title(input("Studio (blank if unknown): ")) or None
    episodes = None
    if kind == "TV":
        episodes = ask("Number of episodes (blank if unknown): ", parse_positive_int, allow_blank=True)
    minutes = ask("Minutes per episode / movie length (blank if unknown): ",
                  parse_positive_int, allow_blank=True)
    year = ask("Year (blank if unknown): ", _parse_year, allow_blank=True)

    anime = make_anime(kind, title=title, genres=genres, studio=studio,
                       episodes=episodes, minutes=minutes, year=year)
    ask_entry_details(anime)
    save(db, anime)


def _parse_year(text):
    year = parse_positive_int(text, allow_blank=False)
    if not 1917 <= year <= 2100:
        raise ValueError("Please enter a year like 2013.")
    return year


def update_show(db):
    show = pick_show(db)
    if show is None:
        return
    print(f"  Current: {show}")
    print("  Press Enter to keep the current value.")
    print("  Status: 1. Watching  2. Completed  3. Plan to Watch  4. Dropped")
    status = ask("  New status: ", parse_status, allow_blank=True)
    rating = ask("  New rating 1-10: ", validate_rating, allow_blank=True)
    progress = None
    new_status = status or show.status
    if new_status == "Completed":
        progress = show.episode_count()
    elif new_status in ("Watching", "Dropped") and show.kind != "Movie":
        progress = ask_progress(show)

    if status is None and rating is None and progress is None:
        print("  Nothing changed.")
        return
    db.update_entry(show.title, status=status, rating=rating, episodes_watched=progress)
    print(f"  Updated: {db.get_show(show.title)}")


def remove_show(db):
    show = pick_show(db)
    if show is None:
        return
    if yes_no(f"Remove '{show.title}' from your watchlist?"):
        db.remove_show(show.title)
        print(f"  Removed '{show.title}'.")


def sort_watchlist(watchlist, sort_by):
    """Sort by 'rating' (highest first, unrated last), 'status' or 'title'."""
    if sort_by == "rating":
        return sorted(watchlist, key=lambda s: (s.rating is None, -(s.rating or 0), s.title.lower()))
    if sort_by == "status":
        return sorted(watchlist, key=lambda s: (VALID_STATUSES.index(s.status), s.title.lower()))
    return sorted(watchlist, key=lambda s: s.title.lower())


def view_watchlist(db):
    watchlist = db.get_watchlist()
    if not watchlist:
        print("  Your watchlist is empty. Add a show first (option 1 or 2).")
        return
    print("Sort by: 1. Rating  2. Status  3. Title")
    choice = ask("Sort by: ", lambda a: parse_menu_choice(a, 1, 3))
    sort_by = {1: "rating", 2: "status", 3: "title"}[choice]

    print(LINE)
    print(f"{'Title':<34} {'Type':<6} {'Rating':>6}  {'Status':<13} {'Progress':>9}")
    print(LINE)
    for show in sort_watchlist(watchlist, sort_by):
        title = show.title if len(show.title) <= 33 else show.title[:30] + "..."
        rating = f"{show.rating}/10" if show.is_rated() else "-"
        total = show.episode_count() or "?"
        print(f"{title:<34} {show.kind:<6} {rating:>6}  {show.status:<13} "
              f"{str(show.watched_episodes()) + '/' + str(total):>9}")
    print(LINE)
    print(f"{len(watchlist)} shows")


def show_stats(db):
    watchlist = db.get_watchlist()
    stats = analysis.compute_stats(watchlist)
    if stats["count"] == 0:
        print("  Your watchlist is empty, so there are no stats yet.")
        return
    avg = stats["average_rating"]
    print(LINE)
    print(f"Shows in watchlist:     {stats['count']}")
    for status in VALID_STATUSES:
        print(f"   {status:<20}{stats['status_counts'].get(status, 0)}")
    print(f"Average rating:         {avg if avg is not None else 'no ratings yet'}")
    print(f"Episodes watched:       {stats['episodes_watched']}")
    print(f"Hours watched (approx): {stats['hours_watched']}")
    print(f"Most-watched studio:    {stats['most_watched_studio'] or 'n/a'}")
    print("Top genres (number of shows):")
    for genre, count in stats["top_genres"].items():
        print(f"   {genre:<20}{count}")
    if stats["rating_by_genre"]:
        print("Your average rating by genre:")
        for genre, rating in list(stats["rating_by_genre"].items())[:8]:
            print(f"   {genre:<20}{rating:.1f}")
    if stats["rating_by_studio"]:
        print("Your average rating by studio:")
        for studio, rating in list(stats["rating_by_studio"].items())[:5]:
            print(f"   {studio:<20}{rating:.1f}")
    print(LINE)


def show_recommendations(db):
    watchlist = db.get_watchlist()
    preferences = recommender.genre_preferences(watchlist)
    if not preferences:
        print("  ! Rate at least one show first so I know what you like.")
        return

    print("  Getting candidate shows (top rated + this season)...")
    candidates, errors = [], []
    for fetch in (api.fetch_top_anime, api.scrape_seasonal):
        try:
            candidates.extend(fetch())
        except api.APIError as err:
            errors.append(str(err))
    if not candidates:
        print(f"  ! Couldn't get any shows to recommend: {errors[0]}")
        return

    picks = recommender.recommend(watchlist, candidates)
    if not picks:
        print("  ! None of the shows found match the genres you rate. Try rating more shows.")
        return
    print(LINE)
    print("Top picks for you:")
    for number, (show, score) in enumerate(picks, start=1):
        print(f"  {number}. {show.title} ({show.kind}, MAL score {show.score or '?'})")
        print(f"     match score {score:.2f} | because you rate: "
              f"{recommender.explain(show, preferences)}")
    print(LINE)
    if yes_no("Add one of these to Plan to Watch?"):
        pick = choose([show for show, _ in picks], lambda s: s.title)
        if pick:
            save(db, pick)


def make_charts(db):
    watchlist = db.get_watchlist()
    for make in (analysis.chart_ratings_by_genre, analysis.chart_shows_per_season):
        try:
            print(f"  Saved chart: {make(watchlist)}")
        except ValueError as err:
            print(f"  ! {err}")


def import_titles(db):
    path = input("Path to the text file (one title per line): ").strip().strip('"')
    try:
        titles, problems = fileio.read_import_file(path)
    except FileNotFoundError:
        print(f"  ! File not found: '{path}'")
        return
    except (OSError, UnicodeDecodeError) as err:
        print(f"  ! Couldn't read the file: {err}")
        return
    for problem in problems:
        print(f"  ! {problem}")
    if not titles:
        print("  ! No titles found in that file.")
        return

    added, skipped, failed = [], [], []
    for title, year in titles:
        try:
            results = api.search_anime(title, limit=5)
        except api.APIError as err:
            print(f"  ! {title}: {err}")
            failed.append(title)
            if "connect" in str(err).lower():
                print("  ! Stopping the import because there's no connection.")
                break
            continue
        finally:
            time.sleep(api.JIKAN_DELAY)
        if not results:
            print(f"  ! Not found: {title}")
            failed.append(title)
            continue
        # Prefer a show from the right year, then an exact title match
        anime = sorted(results, key=lambda a: (bool(year) and a.year != year,
                                               normalize_key(a.title) != normalize_key(title)))[0]
        try:
            db.add_show(anime)
            print(f"  + {anime.title}")
            added.append(anime.title)
        except DuplicateShowError:
            print(f"  = Already saved: {anime.title}")
            skipped.append(anime.title)
    print(f"Import done: {len(added)} added, {len(skipped)} already saved, {len(failed)} failed.")


def export_watchlist(db):
    watchlist = db.get_watchlist()
    if not watchlist:
        print("  Your watchlist is empty, so there's nothing to export.")
        return
    name = input("File name without extension (blank = 'watchlist_export'): ").strip()
    name = clean_title(name) or "watchlist_export"
    try:
        print(f"  Saved {fileio.export_csv(watchlist, name + '.csv')}")
        print(f"  Saved {fileio.export_titles(watchlist, name + '.txt')} (can be imported again)")
    except OSError as err:
        print(f"  ! Couldn't write the file: {err}")


def browse_season(db):
    print("  Loading this season's anime from MyAnimeList...")
    try:
        shows = api.scrape_seasonal()
    except api.APIError as err:
        print(f"  ! Scraping failed: {err}")
        print("  Trying the Jikan API instead...")
        try:
            shows = api.fetch_current_season()
        except api.APIError as err2:
            print(f"  ! {err2}")
            return
    if not shows:
        print("  ! No shows found for this season.")
        return
    top = sorted(shows, key=lambda s: s.score or 0, reverse=True)[:15]
    print(f"Top {len(top)} shows this season ({top[0].season_label()}):")
    pick = choose(top, lambda s: f"{s.title} | {s.score or '?'} | {', '.join(s.genres)}")
    if pick:
        ask_entry_details(pick)
        save(db, pick)


ACTIONS = {
    1: search_and_add, 2: add_manually, 3: update_show, 4: remove_show,
    5: view_watchlist, 6: show_stats, 7: show_recommendations, 8: make_charts,
    9: import_titles, 10: export_watchlist, 11: browse_season,
}


def main():
    parser = argparse.ArgumentParser(description="Anime watchlist tracker")
    parser.add_argument("--db", default=DEFAULT_DB, help="database file to use")
    args = parser.parse_args()

    with WatchlistDB(args.db) as db:
        print("Welcome to Anime Tracker!")
        while True:
            print(MENU)
            try:
                choice = ask("Choose an option: ", lambda a: parse_menu_choice(a, 0, len(ACTIONS)))
                if choice == 0:
                    break
                ACTIONS[choice](db)
            except (KeyboardInterrupt, EOFError):
                print()
                break
            except (ShowNotFoundError, DuplicateShowError) as err:
                print(f"  ! {err}")
            except sqlite3.Error as err:
                print(f"  ! Database problem: {err}")
        print("Goodbye! Your watchlist is saved.")


if __name__ == "__main__":
    main()

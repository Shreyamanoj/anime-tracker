"""
database.py - Saves the watchlist in a SQLite database.

Module 11 (databases and SQL): three tables, and INSERT, SELECT, UPDATE,
DELETE and JOIN queries.

Tables:
    shows        show information (one row per show)
    show_genres  one row per (show, genre) pair
    entries      the user's status, rating and progress for a show
"""

import sqlite3
from datetime import datetime

from models import VALID_STATUSES, make_anime

DEFAULT_DB = "anime_tracker.db"

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS shows (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    mal_id    INTEGER UNIQUE,
    title     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    kind      TEXT NOT NULL,
    studio    TEXT,
    episodes  INTEGER,
    minutes   INTEGER,
    score     REAL,
    season    TEXT,
    year      INTEGER
);

CREATE TABLE IF NOT EXISTS show_genres (
    show_id   INTEGER NOT NULL REFERENCES shows(id) ON DELETE CASCADE,
    genre     TEXT NOT NULL,
    PRIMARY KEY (show_id, genre)
);

CREATE TABLE IF NOT EXISTS entries (
    show_id          INTEGER PRIMARY KEY REFERENCES shows(id) ON DELETE CASCADE,
    status           TEXT NOT NULL CHECK (status IN
                         ({", ".join(repr(s) for s in VALID_STATUSES)})),
    rating           INTEGER CHECK (rating BETWEEN 1 AND 10),
    episodes_watched INTEGER NOT NULL DEFAULT 0,
    added_at         TEXT NOT NULL
);
"""

# One JOIN that brings together a show, the user's entry and its genres
WATCHLIST_QUERY = """
SELECT s.id, s.mal_id, s.title, s.kind, s.studio, s.episodes, s.minutes,
       s.score, s.season, s.year,
       e.status, e.rating, e.episodes_watched,
       GROUP_CONCAT(g.genre, '|') AS genres
FROM shows AS s
JOIN entries AS e ON e.show_id = s.id
LEFT JOIN show_genres AS g ON g.show_id = s.id
{where}
GROUP BY s.id
ORDER BY s.title COLLATE NOCASE
"""


class DuplicateShowError(Exception):
    """Raised when a show is already in the watchlist."""


class ShowNotFoundError(Exception):
    """Raised when a show isn't in the watchlist."""


class WatchlistDB:
    """All database work goes through this class."""

    def __init__(self, path=DEFAULT_DB):
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # Lets us write:  with WatchlistDB() as db:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self.conn.close()

    # --- INSERT -----------------------------------------------------------
    def add_show(self, anime):
        """Add a show and its watchlist entry. Returns the new show id."""
        if self.contains(anime.title, anime.mal_id):
            raise DuplicateShowError(f"'{anime.title}' is already in your watchlist.")
        with self.conn:  # commits on success, rolls back on error
            cur = self.conn.execute(
                """INSERT INTO shows (mal_id, title, kind, studio, episodes,
                                      minutes, score, season, year)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (anime.mal_id, anime.title, anime.kind, anime.studio,
                 anime.episodes, anime.minutes, anime.score, anime.season,
                 anime.year),
            )
            show_id = cur.lastrowid
            self.conn.executemany(
                "INSERT OR IGNORE INTO show_genres (show_id, genre) VALUES (?, ?)",
                [(show_id, genre) for genre in anime.genres],
            )
            self.conn.execute(
                """INSERT INTO entries (show_id, status, rating,
                                        episodes_watched, added_at)
                   VALUES (?, ?, ?, ?, ?)""",
                (show_id, anime.status, anime.rating, anime.episodes_watched,
                 datetime.now().isoformat(timespec="seconds")),
            )
        return show_id

    # --- SELECT -----------------------------------------------------------
    def contains(self, title, mal_id=None):
        """True if a show with this title (or MyAnimeList id) is saved."""
        row = self.conn.execute(
            "SELECT 1 FROM shows WHERE title = ? OR (mal_id IS NOT NULL AND mal_id = ?)",
            (title, mal_id),
        ).fetchone()
        return row is not None

    def get_watchlist(self):
        """Every show in the watchlist, as Series/Movie objects."""
        rows = self.conn.execute(WATCHLIST_QUERY.format(where="")).fetchall()
        return [self._row_to_anime(row) for row in rows]

    def get_show(self, title):
        """One show by exact title (not case sensitive)."""
        rows = self.conn.execute(
            WATCHLIST_QUERY.format(where="WHERE s.title = ?"), (title,)
        ).fetchall()
        if not rows:
            raise ShowNotFoundError(f"'{title}' is not in your watchlist.")
        return self._row_to_anime(rows[0])

    def search_titles(self, text):
        """Titles in the watchlist that contain the text."""
        rows = self.conn.execute(
            "SELECT title FROM shows WHERE title LIKE ? ORDER BY title",
            (f"%{text}%",),
        ).fetchall()
        return [row["title"] for row in rows]

    # --- UPDATE -----------------------------------------------------------
    def update_entry(self, title, status=None, rating=None, episodes_watched=None):
        """Change the status, rating and/or progress of a saved show."""
        show_id = self._show_id(title)
        changes = {"status": status, "rating": rating,
                   "episodes_watched": episodes_watched}
        changes = {col: val for col, val in changes.items() if val is not None}
        if not changes:
            return
        sets = ", ".join(f"{col} = ?" for col in changes)
        with self.conn:
            self.conn.execute(
                f"UPDATE entries SET {sets} WHERE show_id = ?",
                (*changes.values(), show_id),
            )

    # --- DELETE -----------------------------------------------------------
    def remove_show(self, title):
        """Delete a show. Its genres and entry go with it (ON DELETE CASCADE)."""
        show_id = self._show_id(title)
        with self.conn:
            self.conn.execute("DELETE FROM shows WHERE id = ?", (show_id,))

    # --- helpers ------------------------------------------------------------
    def _show_id(self, title):
        row = self.conn.execute(
            "SELECT id FROM shows WHERE title = ?", (title,)
        ).fetchone()
        if row is None:
            raise ShowNotFoundError(f"'{title}' is not in your watchlist.")
        return row["id"]

    @staticmethod
    def _row_to_anime(row):
        genres = sorted(row["genres"].split("|")) if row["genres"] else []
        return make_anime(
            row["kind"],
            title=row["title"], genres=genres, status=row["status"],
            rating=row["rating"], episodes=row["episodes"], score=row["score"],
            studio=row["studio"], season=row["season"], year=row["year"],
            minutes=row["minutes"], mal_id=row["mal_id"],
            episodes_watched=row["episodes_watched"],
        )

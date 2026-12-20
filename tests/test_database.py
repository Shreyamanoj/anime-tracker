"""Tests for the SQLite database (uses a temporary in-memory database)."""

import pytest

from database import DuplicateShowError, ShowNotFoundError, WatchlistDB
from models import Movie


@pytest.fixture
def db(sample_watchlist):
    database = WatchlistDB(":memory:")
    for show in sample_watchlist:
        database.add_show(show)
    yield database
    database.close()


def test_add_and_get_watchlist(db):
    watchlist = db.get_watchlist()
    assert [s.title for s in watchlist] == ["Attack on Titan", "Frieren", "Toradora!", "Your Name"]
    your_name = db.get_show("your name")         # not case sensitive
    assert isinstance(your_name, Movie)
    assert your_name.genres == ["Drama", "Romance"]


def test_duplicate_rejected(db):
    with pytest.raises(DuplicateShowError):
        db.add_show(Movie("YOUR NAME"))


def test_update_entry(db):
    db.update_entry("Frieren", status="Watching", rating=10, episodes_watched=3)
    show = db.get_show("Frieren")
    assert (show.status, show.rating, show.watched_episodes()) == ("Watching", 10, 3)


def test_remove_show_cascades(db):
    db.remove_show("Toradora!")
    assert not db.contains("Toradora!")
    leftover = db.conn.execute("SELECT COUNT(*) FROM show_genres WHERE genre = 'Comedy'").fetchone()[0]
    assert leftover == 0


def test_missing_show_errors(db):
    with pytest.raises(ShowNotFoundError):
        db.remove_show("Not A Real Show")
    with pytest.raises(ShowNotFoundError):
        db.get_show("Not A Real Show")


def test_search_titles(db):
    assert db.search_titles("titan") == ["Attack on Titan"]

"""Tests for the Show / Anime / Series / Movie classes."""

import pytest

from models import Anime, Movie, Series, Show, make_anime


def test_show_needs_a_title():
    with pytest.raises(ValueError):
        Show("   ")


def test_invalid_rating_and_status():
    with pytest.raises(ValueError):
        Series("Naruto", rating=15)
    with pytest.raises(ValueError):
        Series("Naruto", status="Finished")
    show = Series("Naruto")
    with pytest.raises(ValueError):
        show.rating = 0


def test_inheritance():
    assert issubclass(Series, Anime) and issubclass(Movie, Anime)
    assert issubclass(Anime, Show)


def test_series_runtime_overrides():
    show = Series("Attack on Titan", episodes=25, minutes=24)
    assert show.episode_count() == 25
    assert show.total_runtime() == 600


def test_movie_runtime_overrides():
    movie = Movie("Your Name", minutes=106)
    assert movie.episode_count() == 1
    assert movie.total_runtime() == 106


def test_watched_episodes_depends_on_status():
    show = Series("Toradora!", episodes=25, status="Dropped", episodes_watched=5)
    assert show.watched_episodes() == 5
    show.status = "Completed"
    assert show.watched_episodes() == 25
    show.status = "Plan to Watch"
    assert show.watched_episodes() == 0


def test_str_contains_key_info():
    show = Series("Frieren", ["Adventure", "Drama"], "Watching", 10, year=2023)
    text = str(show)
    assert "Frieren (2023)" in text and "10/10" in text and "Adventure" in text


def test_make_anime_picks_class():
    assert isinstance(make_anime("Movie", title="A"), Movie)
    assert isinstance(make_anime("TV", title="B"), Series)
    assert isinstance(make_anime(None, title="C"), Series)


def test_to_dict_and_season_label(sample_watchlist):
    data = sample_watchlist[0].to_dict()
    assert data["title"] == "Attack on Titan"
    assert data["season"] == "Spring 2013"
    assert data["episodes_watched"] == 25
    assert sample_watchlist[2].season_label() == "2016"

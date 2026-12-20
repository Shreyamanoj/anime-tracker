"""Tests for the recommendation logic."""

import pytest

from models import Series
from recommender import explain, genre_preferences, recommend, score_candidate


def test_genre_preferences_averages_ratings(sample_watchlist):
    prefs = genre_preferences(sample_watchlist)
    assert prefs["Action"] == 9.0
    assert prefs["Drama"] == 8.5        # (9 + 8) / 2; Frieren is unrated
    assert prefs["Romance"] == 6.0      # (4 + 8) / 2
    assert "Adventure" not in prefs     # only in an unrated show


def test_score_candidate():
    prefs = {"Action": 9.0, "Romance": 4.0}
    action = Series("A", ["Action"], score=8.0)
    romance = Series("B", ["Romance"], score=8.0)
    unknown = Series("C", ["Horror"], score=9.0)
    assert score_candidate(action, prefs) > score_candidate(romance, prefs)
    assert score_candidate(unknown, prefs) == 0.0
    assert score_candidate(Series("D", []), prefs) == 0.0


def test_recommend_ranks_and_skips_watched(sample_watchlist):
    candidates = [
        Series("Attack on Titan", ["Action", "Drama"], score=8.5),   # already saved
        Series("Frieren", ["Adventure", "Drama"], score=9.3, mal_id=52991),  # saved (by id)
        Series("Vinland Saga", ["Action", "Drama"], score=8.7),
        Series("Kaguya-sama", ["Romance", "Comedy"], score=8.4),
        Series("Spooky Show", ["Horror"], score=9.9),                # no matching genre
        Series("Vinland Saga", ["Action", "Drama"], score=8.7),      # duplicate
    ]
    picks = recommend(sample_watchlist, candidates)
    titles = [show.title for show, _ in picks]
    assert titles == ["Vinland Saga", "Kaguya-sama"]
    assert all(isinstance(pair, tuple) for pair in picks)


def test_recommend_limits_to_count(sample_watchlist):
    candidates = [Series(f"Show {i}", ["Action"], score=7.0 + i / 10) for i in range(10)]
    picks = recommend(sample_watchlist, candidates, count=5)
    assert len(picks) == 5
    assert picks[0][0].title == "Show 9"   # highest MAL score wins the tie


def test_recommend_needs_ratings():
    with pytest.raises(ValueError):
        recommend([Series("Unrated", ["Action"])], [Series("X", ["Action"])])


def test_explain():
    show = Series("X", ["Drama", "Action", "Horror"])
    assert explain(show, {"Action": 9.0, "Drama": 8.5}) == "Action 9.0, Drama 8.5"

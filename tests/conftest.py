"""Shared test setup: lets tests import the project files, plus sample shows."""

import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from models import Movie, Series  # noqa: E402


@pytest.fixture
def sample_watchlist():
    return [
        Series("Attack on Titan", ["Action", "Drama"], "Completed", 9,
               episodes=25, score=8.5, studio="Wit Studio", season="Spring",
               year=2013, minutes=24, mal_id=16498),
        Series("Toradora!", ["Romance", "Comedy"], "Dropped", 4,
               episodes=25, score=8.1, studio="J.C.Staff", season="Fall",
               year=2008, minutes=23, mal_id=4224, episodes_watched=5),
        Movie("Your Name", ["Romance", "Drama"], "Completed", 8,
              score=8.8, studio="CoMix Wave Films", year=2016, minutes=106,
              mal_id=32281),
        Series("Frieren", ["Adventure", "Drama"], "Plan to Watch",
               episodes=28, score=9.3, studio="Madhouse", season="Fall",
               year=2023, minutes=24, mal_id=52991),
    ]

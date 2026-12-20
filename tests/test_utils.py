"""Tests for the regular expression functions in utils.py."""

import pytest

from utils import (clean_title, normalize_key, parse_duration_minutes,
                   parse_menu_choice, parse_positive_int, parse_season,
                   parse_status, parse_title_and_year, validate_rating)


@pytest.mark.parametrize("text, expected", [
    ("Attack on Titan (2013)", ("Attack on Titan", 2013)),
    ("  Frieren   ", ("Frieren", None)),
    ("Steins;Gate(2011)", ("Steins;Gate", 2011)),
    ("Mob Psycho 100", ("Mob Psycho 100", None)),
])
def test_parse_title_and_year(text, expected):
    assert parse_title_and_year(text) == expected


@pytest.mark.parametrize("bad", ["", "   ", None, "[HD]"])
def test_parse_title_and_year_rejects_empty(bad):
    with pytest.raises(ValueError):
        parse_title_and_year(bad)


def test_clean_title_removes_tags_and_spaces():
    assert clean_title("  Naruto   [HD]  (Dub) ") == "Naruto"
    assert clean_title('"Cowboy   Bebop"') == "Cowboy Bebop"
    assert clean_title(None) == ""


@pytest.mark.parametrize("text, expected", [("8", 8), (" 10 ", 10), ("7/10", 7), ("1", 1)])
def test_validate_rating_good(text, expected):
    assert validate_rating(text) == expected


@pytest.mark.parametrize("bad", ["15", "0", "-3", "8.5", "eight", "", "11/10"])
def test_validate_rating_bad(bad):
    with pytest.raises(ValueError):
        validate_rating(bad)


@pytest.mark.parametrize("text, expected", [
    ("1", "Watching"), ("c", "Completed"), ("Plan  to Watch", "Plan to Watch"),
    ("PTW", "Plan to Watch"), ("dropped", "Dropped"),
])
def test_parse_status(text, expected):
    assert parse_status(text) == expected


def test_parse_status_bad():
    with pytest.raises(ValueError):
        parse_status("finished")


def test_parse_menu_choice():
    assert parse_menu_choice(" 3 ", 0, 11) == 3
    for bad in ["12", "-1", "abc", "", "2.5"]:
        with pytest.raises(ValueError):
            parse_menu_choice(bad, 0, 11)


def test_parse_positive_int():
    assert parse_positive_int("12") == 12
    assert parse_positive_int("") is None
    with pytest.raises(ValueError):
        parse_positive_int("", allow_blank=False)
    with pytest.raises(ValueError):
        parse_positive_int("-4")


@pytest.mark.parametrize("text, expected", [
    ("24 min per ep", 24), ("1 hr 47 min", 107), ("2 hr", 120),
    ("Unknown", None), (None, None),
])
def test_parse_duration_minutes(text, expected):
    assert parse_duration_minutes(text) == expected


def test_parse_season():
    assert parse_season("Fall 2023 Anime - MyAnimeList.net") == ("Fall", 2023)
    assert parse_season("no season here") is None


def test_normalize_key():
    assert normalize_key("Steins;Gate") == normalize_key("steins gate")

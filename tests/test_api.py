"""
Tests for api.py. These never use the internet: they feed in fake JSON and
HTML, and replace requests.get with fakes to test the error handling.
"""

import pytest
import requests

import api
from models import Movie, Series

FAKE_JIKAN_ITEM = {
    "mal_id": 16498,
    "title": "Shingeki no Kyojin",
    "title_english": "Attack on Titan",
    "type": "TV",
    "episodes": 25,
    "score": 8.55,
    "duration": "24 min per ep",
    "season": "spring",
    "year": 2013,
    "genres": [{"name": "Action"}, {"name": "Drama"}],
    "studios": [{"name": "Wit Studio"}],
}

FAKE_SEASON_HTML = """
<html><head><title>Fall 2023 Anime - MyAnimeList.net</title></head><body>
<div class="seasonal-anime-list">
  <div class="anime-header">TV (New)</div>
  <div class="seasonal-anime">
    <h2 class="h2_anime_title"><a class="link-title"
        href="https://myanimelist.net/anime/52991/Sousou_no_Frieren">Sousou no Frieren</a></h2>
    <div class="info"><span class="item">Sep 29, 2023</span>
      <span class="item"><span>28 eps</span>, <span>24 min</span></span></div>
    <div class="genres"><span class="genre"><a>Adventure</a></span>
      <span class="genre"><a>Drama</a></span></div>
    <div class="properties"><div class="property"><span class="caption">Studio</span>
      <span class="item"><a>Madhouse</a></span></div></div>
    <div class="score"> 9.31 </div>
  </div>
</div>
<div class="seasonal-anime-list">
  <div class="anime-header">Movie</div>
  <div class="seasonal-anime">
    <h2 class="h2_anime_title"><a href="https://myanimelist.net/anime/1/Some_Movie">Some Movie</a></h2>
  </div>
</div>
</body></html>
"""


class FakeResponse:
    def __init__(self, status_code=200, data=None, text=""):
        self.status_code = status_code
        self._data = data
        self.text = text

    def json(self):
        if self._data is None:
            raise ValueError("no JSON")
        return self._data


def test_anime_from_json():
    show = api.anime_from_json(FAKE_JIKAN_ITEM)
    assert isinstance(show, Series)
    assert show.title == "Attack on Titan"
    assert show.genres == ["Action", "Drama"]
    assert (show.studio, show.minutes, show.season, show.year) == ("Wit Studio", 24, "Spring", 2013)


def test_anime_from_json_movie_and_missing_fields():
    item = {"title": "A Movie", "type": "Movie", "duration": "1 hr 47 min",
            "aired": {"from": "2016-08-26T00:00:00+00:00"}}
    show = api.anime_from_json(item)
    assert isinstance(show, Movie)
    assert (show.minutes, show.year, show.studio) == (107, 2016, "Unknown")


def test_parse_seasonal_page():
    shows = api.parse_seasonal_page(FAKE_SEASON_HTML)
    assert len(shows) == 2
    frieren, movie = shows
    assert frieren.title == "Sousou no Frieren"
    assert frieren.mal_id == 52991
    assert frieren.genres == ["Adventure", "Drama"]
    assert (frieren.episodes, frieren.studio, frieren.score) == (28, "Madhouse", 9.31)
    assert frieren.season_label() == "Fall 2023"
    assert isinstance(movie, Movie)


def test_search_anime_success(monkeypatch):
    monkeypatch.setattr(api.requests, "get",
                        lambda *a, **k: FakeResponse(data={"data": [FAKE_JIKAN_ITEM]}))
    results = api.search_anime("attack on titan")
    assert [r.title for r in results] == ["Attack on Titan"]


def test_search_anime_empty(monkeypatch):
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: FakeResponse(data={"data": []}))
    assert api.search_anime("zzzz") == []


def test_no_internet(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.exceptions.ConnectionError()
    monkeypatch.setattr(api.requests, "get", fail)
    with pytest.raises(api.APIError, match="internet"):
        api.search_anime("naruto")


def test_timeout(monkeypatch):
    def slow(*args, **kwargs):
        raise requests.exceptions.Timeout()
    monkeypatch.setattr(api.requests, "get", slow)
    with pytest.raises(api.APIError, match="too long"):
        api.search_anime("naruto")


@pytest.mark.parametrize("status, message", [(429, "Too many"), (500, "status 500")])
def test_http_errors(monkeypatch, status, message):
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: FakeResponse(status_code=status))
    with pytest.raises(api.APIError, match=message):
        api.search_anime("naruto")


def test_bad_json(monkeypatch):
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: FakeResponse(data=None))
    with pytest.raises(api.APIError, match="format"):
        api.search_anime("naruto")


def test_scrape_empty_page(monkeypatch):
    monkeypatch.setattr(api.requests, "get", lambda *a, **k: FakeResponse(text="<html></html>"))
    with pytest.raises(api.APIError, match="no shows"):
        api.scrape_seasonal()


def test_fetch_current_season(monkeypatch):
    monkeypatch.setattr(api.requests, "get",
                        lambda *a, **k: FakeResponse(data={"data": [FAKE_JIKAN_ITEM]}))
    assert api.fetch_current_season()[0].title == "Attack on Titan"

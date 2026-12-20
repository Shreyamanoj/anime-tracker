"""
api.py - Gets show information from the web.

Module 12 (data on the web): the requests library calls the AniList API
                             and reads the JSON it sends back.
                             (The project first used the Jikan API, but Jikan
                             stopped responding, so it was switched to AniList.)
Module 13 (web scraping):    BeautifulSoup scrapes the MyAnimeList
                             seasonal anime page.

The functions that turn JSON or HTML into Anime objects (anime_from_json and
parse_seasonal_page) don't touch the internet, so the tests can check them
with fake data.
"""

import re
from datetime import date

import requests
from bs4 import BeautifulSoup

from models import make_anime
from utils import clean_title, parse_duration_minutes, parse_season

ANILIST_URL = "https://graphql.anilist.co"
SEASON_URL = "https://myanimelist.net/anime/season"
TIMEOUT = 10          # seconds to wait for a reply
API_DELAY = 0.7       # AniList allows about 90 requests per minute
HEADERS = {"User-Agent": "AnimeTracker student project (Python requests)"}

# The fields we ask AniList for, for every show
SHOW_FIELDS = """
    id idMal format episodes duration averageScore season seasonYear genres
    title { romaji english }
    studios(isMain: true) { nodes { name } }
"""


class APIError(Exception):
    """Something went wrong talking to a website."""


def _send(method, url, **kwargs):
    """Send a request and turn every kind of failure into an APIError."""
    try:
        response = requests.request(method, url, headers=HEADERS, timeout=TIMEOUT, **kwargs)
    except requests.exceptions.Timeout:
        raise APIError("The website didn't answer in time. It may be down; try again later.")
    except requests.exceptions.ConnectionError:
        raise APIError("Could not connect. Check your internet connection.")
    except requests.exceptions.RequestException as err:
        raise APIError(f"The request failed: {err}")

    if response.status_code == 429:
        raise APIError("Too many requests. Wait a minute and try again.")
    if response.status_code != 200:
        raise APIError(f"The website returned an error (status {response.status_code}).")
    return response


def _get(url, params=None):
    return _send("GET", url, params=params)


# -------------------------------------------------------------- AniList API --
def _ask_anilist(query, variables):
    """
    AniList uses GraphQL: we POST a query that names the fields we want,
    and it sends back JSON shaped like {"data": {"Page": {"media": [...]}}}.
    """
    response = _send("POST", ANILIST_URL, json={"query": query, "variables": variables})
    try:
        return response.json()["data"]["Page"]["media"]
    except (ValueError, KeyError, TypeError):
        raise APIError("The API sent back data in a format we didn't expect.")


def anime_from_json(item):
    """Turn one AniList JSON object into a Series or Movie."""
    titles = item.get("title") or {}
    title = titles.get("english") or titles.get("romaji") or ""
    studios = [s["name"] for s in (item.get("studios") or {}).get("nodes", []) if s.get("name")]
    score = item.get("averageScore")          # AniList scores are out of 100
    season = item.get("season")               # e.g. "FALL"
    return make_anime(
        item.get("format") or "TV",            # "TV", "MOVIE", "OVA", ...
        title=clean_title(title),
        genres=list(item.get("genres") or []),
        episodes=item.get("episodes"),
        score=round(score / 10, 1) if score else None,   # 85 -> 8.5
        studio=studios[0] if studios else None,
        season=season.capitalize() if season else None,
        year=item.get("seasonYear"),
        minutes=item.get("duration"),
        mal_id=item.get("idMal"),
    )


def search_anime(query, limit=5):
    """Search AniList for a title. Returns a list of Series/Movie objects."""
    gql = """
    query ($search: String, $perPage: Int) {
      Page(perPage: $perPage) {
        media(search: $search, type: ANIME, isAdult: false) { %s }
      }
    }""" % SHOW_FIELDS
    data = _ask_anilist(gql, {"search": query, "perPage": limit})
    return [anime_from_json(item) for item in data if item.get("title")]


def fetch_top_anime(count=50):
    """The highest rated anime on AniList."""
    gql = """
    query ($perPage: Int) {
      Page(perPage: $perPage) {
        media(type: ANIME, isAdult: false, sort: SCORE_DESC) { %s }
      }
    }""" % SHOW_FIELDS
    data = _ask_anilist(gql, {"perPage": count})
    return [anime_from_json(item) for item in data]


def current_season(today=None):
    """Which anime season a date is in: ("WINTER", 2026) and so on."""
    today = today or date.today()
    seasons = ["WINTER"] * 3 + ["SPRING"] * 3 + ["SUMMER"] * 3 + ["FALL"] * 3
    return seasons[today.month - 1], today.year


def fetch_current_season():
    """This season's anime from AniList (backup if scraping is blocked)."""
    season, year = current_season()
    gql = """
    query ($season: MediaSeason, $year: Int) {
      Page(perPage: 50) {
        media(season: $season, seasonYear: $year, type: ANIME, isAdult: false,
              sort: POPULARITY_DESC) { %s }
      }
    }""" % SHOW_FIELDS
    data = _ask_anilist(gql, {"season": season, "year": year})
    return [anime_from_json(item) for item in data if item.get("title")]


# --------------------------------------------------------------- scraping ---
def parse_seasonal_page(html):
    """
    Read the HTML of a MyAnimeList seasonal page and return a list of
    Series/Movie objects. Each show is a <div class="seasonal-anime">.
    """
    soup = BeautifulSoup(html, "html.parser")
    season_info = parse_season(soup.title.get_text() if soup.title else "")
    season, year = season_info if season_info else (None, None)

    shows = []
    # Shows are grouped in sections with a header like "TV (New)" or "Movie"
    for section in soup.select("div.seasonal-anime-list"):
        header = section.select_one("div.anime-header")
        section_type = header.get_text(strip=True) if header else "TV"
        media_type = "Movie" if section_type.lower().startswith("movie") else "TV"

        for card in section.select("div.seasonal-anime"):
            anime = _parse_card(card, media_type, season, year)
            if anime:
                shows.append(anime)
    return shows


def _parse_card(card, media_type, season, year):
    link = card.select_one("h2.h2_anime_title a") or card.select_one("a.link-title")
    if link is None:
        return None
    title = clean_title(link.get_text())
    if not title:
        return None

    id_match = re.search(r"/anime/(\d+)", link.get("href", ""))
    genres = [a.get_text(strip=True) for a in card.select("span.genre a")]

    info_text = " ".join(s.get_text(" ", strip=True) for s in card.select("div.info span.item"))
    eps_match = re.search(r"(\d+)\s*eps?\b", info_text)

    studio = None
    for prop in card.select("div.property"):
        caption = prop.select_one("span.caption")
        if caption and caption.get_text(strip=True).lower().startswith("studio"):
            item = prop.select_one("span.item a") or prop.select_one("span.item")
            studio = item.get_text(strip=True) if item else None

    score = None
    score_tag = card.select_one("div.score") or card.select_one("div.js-score")
    if score_tag:
        score_match = re.search(r"\d+\.\d+", score_tag.get_text())
        score = float(score_match.group()) if score_match else None

    return make_anime(
        media_type,
        title=title, genres=genres,
        episodes=int(eps_match.group(1)) if eps_match else None,
        score=score, studio=studio, season=season, year=year,
        minutes=parse_duration_minutes(info_text),
        mal_id=int(id_match.group(1)) if id_match else None,
    )


def scrape_seasonal(url=SEASON_URL):
    """Download and parse the current season's anime from MyAnimeList."""
    response = _get(url)
    shows = parse_seasonal_page(response.text)
    if not shows:
        raise APIError("The seasonal page loaded, but no shows were found on it.")
    return shows

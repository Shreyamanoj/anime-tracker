"""
api.py - Gets show information from the web.

Module 12 (data on the web): the requests library calls the Jikan API
                             (an unofficial MyAnimeList API) and reads JSON.
Module 13 (web scraping):    BeautifulSoup scrapes the MyAnimeList
                             seasonal anime page.

The functions that turn JSON or HTML into Anime objects (anime_from_json and
parse_seasonal_page) don't touch the internet, so the tests can check them
with fake data.
"""

import re
import time

import requests
from bs4 import BeautifulSoup

from models import make_anime
from utils import clean_title, parse_duration_minutes, parse_season

JIKAN_BASE = "https://api.jikan.moe/v4"
SEASON_URL = "https://myanimelist.net/anime/season"
TIMEOUT = 10          # seconds to wait for a reply
JIKAN_DELAY = 0.5     # Jikan allows about 3 requests per second
HEADERS = {"User-Agent": "AnimeTracker student project (Python requests)"}


class APIError(Exception):
    """Something went wrong talking to a website."""


def _get(url, params=None):
    """Send a GET request and turn every kind of failure into an APIError."""
    try:
        response = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
    except requests.exceptions.ConnectionError:
        raise APIError("Could not connect. Check your internet connection.")
    except requests.exceptions.Timeout:
        raise APIError("The website took too long to answer. Try again later.")
    except requests.exceptions.RequestException as err:
        raise APIError(f"The request failed: {err}")

    if response.status_code == 429:
        raise APIError("Too many requests. Wait a few seconds and try again.")
    if response.status_code != 200:
        raise APIError(f"The website returned an error (status {response.status_code}).")
    return response


# ---------------------------------------------------------------- Jikan API --
def anime_from_json(item):
    """Turn one Jikan JSON object into a Series or Movie."""
    title = item.get("title_english") or item.get("title") or ""
    genres = [g["name"] for g in item.get("genres", []) if g.get("name")]
    studios = [s["name"] for s in item.get("studios", []) if s.get("name")]
    season = item.get("season")
    return make_anime(
        item.get("type") or "TV",
        title=clean_title(title),
        genres=genres,
        episodes=item.get("episodes"),
        score=item.get("score"),
        studio=studios[0] if studios else None,
        season=season.capitalize() if season else None,
        year=item.get("year") or _year_from_aired(item),
        minutes=parse_duration_minutes(item.get("duration")),
        mal_id=item.get("mal_id"),
    )


def _year_from_aired(item):
    """Fallback: pull the year out of the 'aired' date if 'year' is missing."""
    aired_from = (item.get("aired") or {}).get("from") or ""
    match = re.match(r"(\d{4})", aired_from)
    return int(match.group(1)) if match else None


def search_anime(query, limit=5):
    """Search Jikan for a title. Returns a list of Series/Movie objects."""
    response = _get(f"{JIKAN_BASE}/anime",
                    params={"q": query, "limit": limit, "sfw": "true"})
    try:
        data = response.json()["data"]
    except (ValueError, KeyError):
        raise APIError("The API sent back data in a format we didn't expect.")
    return [anime_from_json(item) for item in data if item.get("title")]


def fetch_top_anime(pages=2):
    """The top rated anime on MyAnimeList (25 per page)."""
    results = []
    for page in range(1, pages + 1):
        response = _get(f"{JIKAN_BASE}/top/anime", params={"page": page})
        try:
            data = response.json()["data"]
        except (ValueError, KeyError):
            raise APIError("The API sent back data in a format we didn't expect.")
        results.extend(anime_from_json(item) for item in data)
        if page < pages:
            time.sleep(JIKAN_DELAY)
    return results


def fetch_current_season():
    """This season's anime from Jikan (backup if scraping is blocked)."""
    response = _get(f"{JIKAN_BASE}/seasons/now", params={"sfw": "true"})
    try:
        data = response.json()["data"]
    except (ValueError, KeyError):
        raise APIError("The API sent back data in a format we didn't expect.")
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

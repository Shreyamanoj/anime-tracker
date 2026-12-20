"""
utils.py - Regular expressions for parsing and validating input.

Module 8 (regular expressions): every function here uses the re module to
read user input or clean up text that comes from the web.
"""

import re

from models import VALID_STATUSES

# "Attack on Titan (2013)"  ->  title = "Attack on Titan", year = "2013"
TITLE_YEAR_RE = re.compile(r"^\s*(?P<title>.+?)\s*\((?P<year>(?:19|20)\d{2})\)\s*$")

# "8", " 10 ", "7/10"  ->  the number 1-10
RATING_RE = re.compile(r"^\s*(?P<rating>10|[1-9])\s*(?:/\s*10)?\s*$")

# Tags that sneak into titles: "[HD]", "(Dub)", "(Sub)"
TAG_RE = re.compile(r"\[[^\]]*\]|\((?:dub|sub|dubbed|subbed)\)", re.IGNORECASE)

# "24 min per ep", "1 hr 47 min", "2 hr"
HOURS_RE = re.compile(r"(\d+)\s*hr", re.IGNORECASE)
MINUTES_RE = re.compile(r"(\d+)\s*min", re.IGNORECASE)

# "Fall 2023 Anime - MyAnimeList.net"  ->  ("Fall", "2023")
SEASON_RE = re.compile(r"\b(Winter|Spring|Summer|Fall)\s+((?:19|20)\d{2})\b",
                       re.IGNORECASE)

# Status shortcuts the user can type
STATUS_SHORTCUTS = {
    "1": "Watching", "w": "Watching", "watching": "Watching",
    "2": "Completed", "c": "Completed", "completed": "Completed",
    "3": "Plan to Watch", "p": "Plan to Watch", "ptw": "Plan to Watch",
    "plan to watch": "Plan to Watch",
    "4": "Dropped", "d": "Dropped", "dropped": "Dropped",
}


def clean_title(text):
    """Remove tags like [HD] or (Dub), extra spaces, and stray punctuation."""
    if text is None:
        return ""
    text = TAG_RE.sub("", text)
    text = re.sub(r"\s+", " ", text)          # collapse runs of whitespace
    text = text.strip(" \t\"'-_.,;:")          # trim junk at the ends
    return text


def parse_title_and_year(text):
    """
    Split "Attack on Titan (2013)" into ("Attack on Titan", 2013).
    If there is no year, the year is None. Raises ValueError on empty input.
    """
    if text is None or not text.strip():
        raise ValueError("Please type a show title.")
    match = TITLE_YEAR_RE.match(text)
    if match:
        title = clean_title(match.group("title"))
        year = int(match.group("year"))
    else:
        title = clean_title(text)
        year = None
    if not title:
        raise ValueError("That doesn't look like a show title.")
    return title, year


def validate_rating(text):
    """Turn "8" or "8/10" into the int 8. Raises ValueError if not 1-10."""
    match = RATING_RE.match(str(text))
    if not match:
        raise ValueError(
            f"'{str(text).strip()}' is not a valid rating. "
            "Enter a whole number from 1 to 10."
        )
    return int(match.group("rating"))


def parse_status(text):
    """Turn "2", "c" or "completed" into "Completed". Raises ValueError."""
    key = re.sub(r"\s+", " ", str(text)).strip().lower()
    if key in STATUS_SHORTCUTS:
        return STATUS_SHORTCUTS[key]
    raise ValueError(
        f"'{str(text).strip()}' is not a valid status. "
        f"Choose 1-4: {', '.join(VALID_STATUSES)}."
    )


def parse_menu_choice(text, low, high):
    """Make sure a menu choice is a whole number between low and high."""
    if not re.fullmatch(r"\s*\d+\s*", str(text)):
        raise ValueError(f"Please enter a number from {low} to {high}.")
    choice = int(text)
    if not low <= choice <= high:
        raise ValueError(f"Please enter a number from {low} to {high}.")
    return choice


def parse_positive_int(text, allow_blank=True):
    """Read a whole number >= 0 (blank gives None if allowed)."""
    text = str(text).strip()
    if text == "" and allow_blank:
        return None
    if not re.fullmatch(r"\d+", text):
        raise ValueError(f"'{text}' is not a whole number.")
    return int(text)


def parse_duration_minutes(text):
    """Turn "24 min per ep" into 24 and "1 hr 47 min" into 107."""
    if not text:
        return None
    hours = HOURS_RE.search(text)
    minutes = MINUTES_RE.search(text)
    if not hours and not minutes:
        return None
    total = 0
    if hours:
        total += int(hours.group(1)) * 60
    if minutes:
        total += int(minutes.group(1))
    return total


def parse_season(text):
    """Find a season like "Fall 2023" in text. Returns ("Fall", 2023) or None."""
    if not text:
        return None
    match = SEASON_RE.search(text)
    if not match:
        return None
    return match.group(1).capitalize(), int(match.group(2))


def normalize_key(title):
    """Lowercase, letters and digits only; used to compare titles."""
    return re.sub(r"[^a-z0-9]", "", str(title).lower())

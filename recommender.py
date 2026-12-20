"""
recommender.py - Suggests shows based on the genres the user rates highest.

How it works:
1. For every genre in the user's rated shows, find the average rating the
   user gave.  e.g. {"Action": 9.0, "Romance": 4.5}
2. For each candidate show, its "genre fit" is the average of those numbers
   over the candidate's genres (a genre the user hasn't rated counts as 0).
3. Final score = 80% genre fit + 20% MyAnimeList score.
4. Skip shows already in the watchlist and return the top 5.

Uses dictionaries, sets, tuples, list comprehensions and sorted(key=)
(Modules 5-6).
"""

from utils import normalize_key


def genre_preferences(watchlist):
    """Average rating the user gives each genre: {genre: average}."""
    totals = {}   # genre -> [sum of ratings, count]
    for show in watchlist:
        if not show.is_rated():
            continue
        for genre in show.genres:
            total = totals.setdefault(genre, [0, 0])
            total[0] += show.rating
            total[1] += 1
    return {genre: round(s / n, 2) for genre, (s, n) in totals.items()}


def score_candidate(candidate, preferences):
    """How well one show matches the user's taste (0 means no match)."""
    if not candidate.genres:
        return 0.0
    fit = sum(preferences.get(g, 0) for g in candidate.genres) / len(candidate.genres)
    if fit == 0:
        return 0.0
    quality = candidate.score or 0
    return round(fit * 0.8 + quality * 0.2, 2)


def recommend(watchlist, candidates, count=5):
    """
    Return the top `count` recommendations as (show, score) tuples.
    Raises ValueError if the user hasn't rated anything yet.
    """
    preferences = genre_preferences(watchlist)
    if not preferences:
        raise ValueError("Rate at least one show (that has genres) to get recommendations.")

    # Sets make "already seen?" checks fast
    seen_titles = {normalize_key(show.title) for show in watchlist}
    seen_ids = {show.mal_id for show in watchlist if show.mal_id}

    picks = {}   # normalized title -> (show, score); also removes duplicates
    for show in candidates:
        key = normalize_key(show.title)
        if key in seen_titles or (show.mal_id and show.mal_id in seen_ids):
            continue
        if show.score is None:  # no score yet, so skip it
            continue
        score = score_candidate(show, preferences)
        if score > 0 and (key not in picks or score > picks[key][1]):
            picks[key] = (show, score)

    ranked = sorted(picks.values(), key=lambda pair: (-pair[1], pair[0].title))
    return ranked[:count]


def explain(show, preferences):
    """A short reason, e.g. 'Action 9.0, Drama 8.0'."""
    matches = sorted(
        ((g, preferences[g]) for g in show.genres if g in preferences),
        key=lambda pair: -pair[1],
    )
    return ", ".join(f"{genre} {avg:.1f}" for genre, avg in matches)

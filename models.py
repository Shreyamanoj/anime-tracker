"""
models.py - Classes that represent the shows in the watchlist.

Module 4 (OOP basics):    the Anime class with attributes and a __str__ method.
Module 7 (advanced OOP):  the Show base class, and the Series and Movie
                          subclasses that override how episodes and runtime
                          are calculated.

Class hierarchy:

    Show                 base class: title, genres, status, rating
     └── Anime           adds show info from the API (studio, episodes, score...)
          ├── Series     TV / ONA / OVA / Special: many episodes
          └── Movie      a single film: 1 "episode", runtime in minutes
"""

VALID_STATUSES = ("Watching", "Completed", "Plan to Watch", "Dropped")


class Show:
    """Base class for anything the user can put on their watchlist."""

    def __init__(self, title, genres=None, status="Plan to Watch", rating=None):
        if not title or not str(title).strip():
            raise ValueError("A show must have a title.")
        self.title = str(title).strip()
        self.genres = list(genres) if genres else []
        self.status = status      # goes through the property setter below
        self.rating = rating      # goes through the property setter below

    # --- properties with validation -------------------------------------
    @property
    def status(self):
        return self._status

    @status.setter
    def status(self, value):
        if value not in VALID_STATUSES:
            raise ValueError(
                f"Status must be one of: {', '.join(VALID_STATUSES)}."
            )
        self._status = value

    @property
    def rating(self):
        return self._rating

    @rating.setter
    def rating(self, value):
        if value is not None:
            if not isinstance(value, int) or not 1 <= value <= 10:
                raise ValueError("Rating must be a whole number from 1 to 10.")
        self._rating = value

    # --- methods that subclasses override -------------------------------
    def episode_count(self):
        """Total number of episodes. Subclasses override this."""
        return 0

    def total_runtime(self):
        """Total runtime in minutes. Subclasses override this."""
        return 0

    def is_rated(self):
        return self.rating is not None

    def __str__(self):
        rating = f"{self.rating}/10" if self.is_rated() else "unrated"
        return f"{self.title} [{self.status}, {rating}]"


class Anime(Show):
    """An anime with information pulled from the Jikan API."""

    kind = "Anime"

    def __init__(self, title, genres=None, status="Plan to Watch", rating=None,
                 episodes=None, score=None, studio=None, season=None,
                 year=None, minutes=None, mal_id=None, episodes_watched=0):
        super().__init__(title, genres, status, rating)
        self.episodes = episodes          # may be None if still airing
        self.score = score                # MyAnimeList community score
        self.studio = studio or "Unknown"
        self.season = season              # "Winter", "Spring", "Summer", "Fall"
        self.year = year
        self.minutes = minutes            # minutes per episode (or movie length)
        self.mal_id = mal_id
        self.episodes_watched = episodes_watched or 0

    def episode_count(self):
        return self.episodes or 0

    def total_runtime(self):
        return self.episode_count() * (self.minutes or 0)

    def watched_episodes(self):
        """How many episodes the user has actually watched."""
        if self.status == "Completed":
            return self.episode_count()
        if self.status == "Plan to Watch":
            return 0
        return self.episodes_watched

    def season_label(self):
        """For example 'Fall 2023', or 'Unknown' if there is no year."""
        if self.season and self.year:
            return f"{self.season} {self.year}"
        if self.year:
            return str(self.year)
        return "Unknown"

    def to_dict(self):
        """A plain dictionary, used for pandas and for exporting."""
        return {
            "title": self.title,
            "kind": self.kind,
            "genres": list(self.genres),
            "studio": self.studio,
            "episodes": self.episode_count(),
            "minutes": self.minutes,
            "score": self.score,
            "season": self.season_label(),
            "year": self.year,
            "status": self.status,
            "rating": self.rating,
            "episodes_watched": self.watched_episodes(),
        }

    def __str__(self):
        rating = f"{self.rating}/10" if self.is_rated() else "  -  "
        genres = ", ".join(self.genres) if self.genres else "no genres listed"
        year = f" ({self.year})" if self.year else ""
        return (f"{self.title}{year} | {self.kind} | {rating} | "
                f"{self.status} | {genres}")


class Series(Anime):
    """A TV series (or ONA / OVA / Special) with many episodes."""

    kind = "Series"

    def total_runtime(self):
        # Override: every episode times the length of one episode
        return self.episode_count() * (self.minutes or 24)


class Movie(Anime):
    """A movie: counts as one episode, and its runtime is the film length."""

    kind = "Movie"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.episodes = 1

    def episode_count(self):
        # Override: a movie is always exactly one "episode"
        return 1

    def total_runtime(self):
        # Override: runtime is just the film's length
        return self.minutes or 0

    def watched_episodes(self):
        return 1 if self.status == "Completed" else 0


def make_anime(media_type, **kwargs):
    """Build a Movie or a Series depending on the media type text."""
    if media_type and media_type.strip().lower() == "movie":
        return Movie(**kwargs)
    return Series(**kwargs)

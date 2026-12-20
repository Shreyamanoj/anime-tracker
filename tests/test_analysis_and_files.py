"""Tests for the pandas stats, the charts, and file import/export."""

import os

import pytest

import analysis
import fileio
from main import sort_watchlist


def test_compute_stats(sample_watchlist):
    stats = analysis.compute_stats(sample_watchlist)
    assert stats["count"] == 4
    assert stats["average_rating"] == 7.0              # (9 + 4 + 8) / 3
    assert stats["episodes_watched"] == 25 + 5 + 1      # AoT + Toradora + movie
    assert stats["most_watched_studio"] == "Wit Studio"
    assert stats["top_genres"]["Drama"] == 3
    assert list(stats["rating_by_genre"])[0] == "Action"
    assert stats["hours_watched"] == round((25 * 24 + 5 * 23 + 106) / 60, 1)


def test_compute_stats_empty():
    assert analysis.compute_stats([]) == {"count": 0}


def test_charts_are_saved(sample_watchlist, tmp_path):
    for make in (analysis.chart_ratings_by_genre, analysis.chart_shows_per_season):
        path = make(sample_watchlist, folder=tmp_path)
        assert os.path.exists(path) and os.path.getsize(path) > 0


def test_chart_errors_on_empty(tmp_path):
    with pytest.raises(ValueError):
        analysis.chart_ratings_by_genre([], folder=tmp_path)
    with pytest.raises(ValueError):
        analysis.chart_shows_per_season([], folder=tmp_path)


def test_read_import_file(tmp_path):
    path = tmp_path / "list.txt"
    path.write_text("# my list\nAttack on Titan (2013)\n\nFrieren\nfrieren\n[HD]\n",
                    encoding="utf-8")
    titles, problems = fileio.read_import_file(path)
    assert titles == [("Attack on Titan", 2013), ("Frieren", None)]
    assert len(problems) == 2            # duplicate line + junk line


def test_read_import_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        fileio.read_import_file(tmp_path / "nope.txt")


def test_export_round_trip(sample_watchlist, tmp_path):
    txt = fileio.export_titles(sample_watchlist, tmp_path / "out.txt")
    csv_path = fileio.export_csv(sample_watchlist, tmp_path / "out.csv")
    titles, problems = fileio.read_import_file(txt)
    assert ("Attack on Titan", 2013) in titles and not problems
    assert "Attack on Titan" in open(csv_path, encoding="utf-8").read()


def test_sort_watchlist(sample_watchlist):
    by_rating = [s.title for s in sort_watchlist(sample_watchlist, "rating")]
    assert by_rating == ["Attack on Titan", "Your Name", "Toradora!", "Frieren"]
    by_status = [s.status for s in sort_watchlist(sample_watchlist, "status")]
    assert by_status == ["Completed", "Completed", "Plan to Watch", "Dropped"]

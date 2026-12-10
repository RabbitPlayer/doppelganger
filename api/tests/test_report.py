from app.importers import _opening_from_chesscom
from app.report import build_report, opening_family

from .fixtures import game


def test_report_counts_results_and_colours():
    games = [
        game("e4 e5 Nf3 Nc6 Bb5 a6", color="white", score=1.0, played_at=3),
        game("d4 d5 c4 e6", color="black", score=0.0, played_at=2),
        game("e4 c5 Nf3 d6", color="white", score=0.5, played_at=1),
    ]
    report = build_report("lichess", "tester", games)
    overall = report["results"]["overall"]
    assert (overall["games"], overall["wins"], overall["draws"], overall["losses"]) == (3, 1, 1, 1)
    assert overall["score_pct"] == 50
    assert [b["games"] for b in report["results"]["by_color"]] == [2, 1]
    assert report["ratings"] == [{"speed": "Blitz", "rating": 1500}]


def test_empty_report():
    assert build_report("lichess", "nobody", [])["empty"] is True


def test_opening_family_groups_variations():
    assert opening_family("Sicilian Defense: Alapin Variation") == "Sicilian Defense"
    assert opening_family("Closed Sicilian Defense Traditional Line") == "Sicilian Defense"
    assert opening_family("Caro-Kann Defense Main Line") == "Caro-Kann Defense"


def test_chesscom_opening_names_are_cleaned():
    def name(slug: str) -> str:
        return _opening_from_chesscom({"eco": f"https://www.chess.com/openings/{slug}"}, {})

    assert name("London-System-6.Qb3-c4-axb6") == "London System"
    assert name("London-System...6.Qb3-c4-axb6") == "London System"
    assert name("Kings-Pawn-Opening-Kings-Knight-Variation") == "King's Pawn Game King's Knight Variation"
    assert name("Van-t-Kruijs-Opening") == "Van't Kruijs Opening"
    assert name("Giuoco-Piano-Game-O-Nf6") == "Italian Game"
    assert name("Modern-Defense-with-d4-Bg7") == "Modern Defense"
    assert name("Undefined") == "Unknown"
    assert _opening_from_chesscom({}, {}) == "Unknown"  # game without an opening address

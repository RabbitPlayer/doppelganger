"""Signed games: the server stamps every game it plays, so the review only works on games played here."""

from app.twin.signing import GameKey, GameSigner

KEY = GameKey(game_id="g1", platform="lichess", username="Tester", speed="blitz", level="plus200")
MOVES = ["e2e4", "e7e5", "g1f3"]


def test_a_signed_game_checks_out():
    signer = GameSigner(b"secret")
    token = signer.sign(KEY, MOVES)
    assert signer.check(token, "lichess", "Tester", "blitz", MOVES) == KEY


def test_the_player_name_is_not_case_sensitive():
    signer = GameSigner(b"secret")
    token = signer.sign(KEY, MOVES)
    assert signer.check(token, "lichess", "tester", "blitz", MOVES) is not None


def test_other_moves_fail():
    signer = GameSigner(b"secret")
    token = signer.sign(KEY, MOVES)
    assert signer.check(token, "lichess", "Tester", "blitz", MOVES[:-1]) is None
    assert signer.check(token, "lichess", "Tester", "blitz", MOVES + ["b8c6"]) is None
    assert signer.check(token, "lichess", "Tester", "blitz", ["d2d4", "e7e5", "g1f3"]) is None


def test_another_twin_or_time_control_fails():
    signer = GameSigner(b"secret")
    token = signer.sign(KEY, MOVES)
    assert signer.check(token, "chesscom", "Tester", "blitz", MOVES) is None
    assert signer.check(token, "lichess", "Someone", "blitz", MOVES) is None
    assert signer.check(token, "lichess", "Tester", "bullet", MOVES) is None


def test_the_level_cannot_be_changed_in_the_token():
    signer = GameSigner(b"secret")
    game_id, _level, sig = signer.sign(KEY, MOVES).split(".")
    assert signer.check(f"{game_id}.twin.{sig}", "lichess", "Tester", "blitz", MOVES) is None


def test_a_token_from_another_secret_fails():
    token = GameSigner(b"other secret").sign(KEY, MOVES)
    assert GameSigner(b"secret").check(token, "lichess", "Tester", "blitz", MOVES) is None


def test_made_up_tokens_fail():
    signer = GameSigner(b"secret")
    for token in (None, "", "abc", "a.b", "a.b.c.d", "g1.plus200.0000", "g1.plus200.é"):
        assert signer.check(token, "lichess", "Tester", "blitz", MOVES) is None
    assert not signer.check_position("é", "8/8/8/8/8/8/8/K6k w - - 0 1")


def test_new_games_get_different_ids():
    signer = GameSigner(b"secret")
    assert signer.new_game_id() != signer.new_game_id()


def test_same_game_and_moves_give_the_same_random_choices():
    signer = GameSigner(b"secret")
    first = signer.rng(KEY, MOVES).random()
    assert signer.rng(KEY, MOVES).random() == first
    assert signer.rng(KEY, MOVES + ["b8c6"]).random() != first
    other_game = GameKey("g2", KEY.platform, KEY.username, KEY.speed, KEY.level)
    assert signer.rng(other_game, MOVES).random() != first


def test_a_position_token_only_fits_its_position():
    signer = GameSigner(b"secret")
    fen = "2k5/p5R1/Pp3n2/1PP5/3K4/7p/8/8 w - - 0 48"
    token = signer.sign_position(fen)
    assert signer.check_position(token, fen)
    assert not signer.check_position(token, fen.replace("w", "b"))
    assert not signer.check_position(None, fen)
    assert not GameSigner(b"other secret").check_position(token, fen)


def test_the_secret_comes_from_GAME_SECRET(monkeypatch):
    monkeypatch.setenv("GAME_SECRET", "from the environment")
    token = GameSigner.from_env().sign(KEY, MOVES)
    assert GameSigner(b"from the environment").check(token, "lichess", "Tester", "blitz", MOVES) == KEY


def test_without_GAME_SECRET_each_server_start_gets_its_own_secret(monkeypatch):
    monkeypatch.delenv("GAME_SECRET", raising=False)
    token = GameSigner.from_env().sign(KEY, MOVES)
    assert GameSigner.from_env().check(token, "lichess", "Tester", "blitz", MOVES) is None

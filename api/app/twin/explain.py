"""One plain sentence (English or Russian) about a mistake, for the after-game review.

Fixed chess rules, no AI: we look at the position, your move, and Stockfish's lines (what the twin would
reply, and what the best play was) and pick the first rule that fits, e.g. "This put your rook on h7 where
your twin's knight can take it for free." Stockfish's lines are only read here, never shown as moves.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

import chess

from ..lang import PIECES, count, t
from .judge import MATE_SCORE
from .player import win_chances

PIECE_VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
# Who you're playing, in the sentences: (English, Russian nominative, Russian genitive).
OPPONENTS = {"twin": ("your twin", "двойник", "двойника"), "opponent": ("your opponent", "соперник", "соперника")}
MIN_MATERIAL = 2  # points: losing (or missing) less than this isn't called a lost piece
LINE_PLIES = 6  # how far into a line we count material


def mate_in(cp: int) -> int | None:
    """Moves to mate for a mate score (+ = the side this score is for mates), else None."""
    if abs(cp) > MATE_SCORE - 1000:
        return MATE_SCORE - abs(cp)
    return None


def _follow(board: chess.Board, line: Sequence[str], plies: int) -> tuple[int, Counter]:
    """Material (points) the side to move wins along the line, and which pieces: +1 for each kind it wins, -1 for each it
    loses, so a trade cancels out. Counted at the end of the longest part of the line (up to `plies`) whose next move
    isn't a capture, so a line cut in the middle of an exchange doesn't count half of it."""
    b = board.copy(stack=False)
    me = b.turn
    balance, pieces = 0, Counter()
    settled = (0, Counter())
    for i, uci in enumerate(line[:plies]):
        move = chess.Move.from_uci(uci)
        if move not in b.legal_moves:
            break
        captured = b.piece_at(move.to_square)
        if b.is_en_passant(move):
            captured = chess.Piece(chess.PAWN, not b.turn)
        gain = PIECE_VALUES[captured.piece_type] if captured else 0
        if move.promotion:
            gain += PIECE_VALUES[move.promotion] - 1
        sign = 1 if b.turn == me else -1
        balance += sign * gain
        if captured:
            pieces[captured.piece_type] += sign
        b.push(move)
        nxt = chess.Move.from_uci(line[i + 1]) if i + 1 < min(len(line), plies) else None
        if nxt is None or not (b.is_capture(nxt) if nxt in b.legal_moves else False):
            settled = (balance, pieces.copy())
    return settled


def _biggest(pieces: Counter, sign: int) -> chess.PieceType | None:
    """The most valuable kind of piece won (sign 1) or lost (sign -1) on balance."""
    kinds = [kind for kind, n in pieces.items() if n * sign > 0]
    return max(kinds, key=PIECE_VALUES.get) if kinds else None


def line_gain(board: chess.Board, line: Sequence[str], plies: int = LINE_PLIES) -> tuple[int, chess.PieceType | None]:
    """Material (points) the side to move wins along the line, and the biggest piece it wins (traded ones don't count)."""
    balance, pieces = _follow(board, line, plies)
    return balance, _biggest(pieces, 1)


def _name(piece_type: chess.PieceType) -> str:
    return chess.piece_name(piece_type)


def _moves(n: int) -> str:
    return t("1 move" if n == 1 else f"{n} moves", count(n, "ход", "хода", "ходов"))


def _hanging(before: chess.Board, played: chess.Move, reply_line: Sequence[str], lost: int,
             who: tuple[str, str, str]) -> tuple[str, str] | None:
    """A piece of yours the twin takes with one of its next 2 moves, that was already attackable right after
    your move: undefended, or attacked by a cheaper piece. `lost`: your net material loss, your move included."""
    after = before.copy(stack=False)
    you = after.turn
    after.push(played)
    if lost < MIN_MATERIAL:
        return None
    b = after.copy(stack=False)
    moved_away: set[chess.Square] = set()
    for i, uci in enumerate(reply_line[:3]):
        move = chess.Move.from_uci(uci)
        if move not in b.legal_moves:
            return None
        if b.turn == you:
            moved_away.add(move.from_square)
        else:
            sq = move.to_square
            victim = after.piece_at(sq)  # the piece that stood there right after your move...
            capturer = b.piece_at(move.from_square)
            if (
                b.is_capture(move)
                and victim is not None
                and b.piece_at(sq) == victim  # ...and is still the one taken
                and victim.color == you
                and victim.piece_type != chess.KING
                and sq not in moved_away
                and after.attackers(not you, sq)
            ):
                undefended = not after.attackers(you, sq)
                cheaper = PIECE_VALUES[capturer.piece_type] < PIECE_VALUES[victim.piece_type]
                if undefended or cheaper:
                    piece, attacker, square = _name(victim.piece_type), _name(capturer.piece_type), chess.square_name(sq)
                    yours, theirs = PIECES[piece], PIECES[attacker]
                    if sq == played.to_square:
                        how = "can take it for free" if undefended else "can win it"
                        how_ru = f"может забрать {yours.it} бесплатно" if undefended else f"может {yours.it} выиграть"
                        return "hanging_moved", t(
                            f"This put your {piece} on {square} where {who[0]}'s {attacker} {how}.",
                            f"После этого хода {yours.your} {yours.nom} на {square} под боем: {theirs.nom} {who[2]} {how_ru}.",
                        )
                    return "hanging", t(
                        f"This leaves your {piece} on {square} attacked by {who[0]}'s {attacker}, so {who[0]} wins it.",
                        f"Этот ход оставляет {yours.your_acc} {yours.acc} на {square} под боем: "
                        f"{theirs.nom} {who[2]} {yours.it} забирает.",
                    )
        b.push(move)
    return None


def _fork(before: chess.Board, played: chess.Move, reply_line: Sequence[str], lost: int,
          who: tuple[str, str, str]) -> tuple[str, str] | None:
    """The twin's next move attacks two things at once (your king, or pieces it can win) and wins material."""
    if not reply_line:
        return None
    after = before.copy(stack=False)
    you = after.turn
    after.push(played)
    first = chess.Move.from_uci(reply_line[0])
    if first not in after.legal_moves or lost < MIN_MATERIAL:
        return None
    if len(reply_line) > 1 and chess.Move.from_uci(reply_line[1]).to_square == first.to_square:
        return None  # you just take the piece that attacks: a trade, not a fork
    san = after.san(first)
    b = after.copy(stack=False)
    b.push(first)
    attacker = b.piece_at(first.to_square)
    targets: list[chess.PieceType] = []
    for sq in b.attacks(first.to_square):
        piece = b.piece_at(sq)
        if piece is None or piece.color != you:
            continue
        if piece.piece_type == chess.KING:
            targets.append(chess.KING)
        elif PIECE_VALUES[piece.piece_type] > PIECE_VALUES[attacker.piece_type] or not b.attackers(you, sq):
            targets.append(piece.piece_type)
    if len(targets) < 2:
        return None
    targets.sort(key=lambda target: (target != chess.KING, -PIECE_VALUES[target]))
    first_name, second_name = _name(targets[0]), _name(targets[1])
    what = f"both your {first_name}s" if first_name == second_name else f"your {first_name} and your {second_name}"
    one, two = PIECES[first_name], PIECES[second_name]
    what_ru = one.both if one is two else f"{one.your_acc} {one.acc} и {two.acc}"
    return "fork", t(f"This allows {san}, which attacks {what} at once (a fork).",
                     f"Теперь у {who[2]} есть {san} с вилкой: нападение сразу на {what_ru}.")


def explain(
    board: chess.Board,
    played: str,
    cp_before: int,
    cp_after: int,
    best_line: Sequence[str],
    reply_line: Sequence[str],
    rating: int,
    better: str | None = None,
    better_line: Sequence[str] = (),
    opponent: str = "twin",
) -> tuple[str, str]:
    """(kind, sentence) for your move `played` in `board` (you to move).
    cp_before: the position's score with best play, cp_after: after your move (both from your view).
    best_line: Stockfish's line from `board`; reply_line: its line after your move (the twin's reply first);
    rating: yours (what a score is worth depends on it);
    better / better_line: Twin +200's move and Stockfish's line after it;
    opponent: who the sentence talks about, "twin" (a game played here) or "opponent" (one of your real games)."""
    who = OPPONENTS[opponent]
    move = chess.Move.from_uci(played)

    n = mate_in(cp_after)
    if n is not None and cp_after < 0:
        when = "next move" if n == 1 else f"in {_moves(n)}"
        when_ru = "следующим ходом" if n == 1 else f"в {_moves(n)}"
        return "allows_mate", t(f"This lets {who[0]} checkmate you {when}.",
                                f"Теперь {who[1]} может поставить тебе мат {when_ru}.")

    # Net material for you along your move and the twin's reply line: a capture by your own move counts too,
    # so an even trade or a recapture isn't called a lost piece or a missed win.
    net, pieces = _follow(board, [played, *reply_line], LINE_PLIES + 1)
    lost = -net
    found = _hanging(board, move, reply_line, lost, who) or _fork(board, move, reply_line, lost, who)
    if found:
        return found

    n = mate_in(cp_before)
    if n is not None and cp_before > 0:
        return "missed_mate", t(f"You had checkmate here in {_moves(n)}. Try to find it.",
                                f"Здесь был мат в {_moves(n)}. Попробуй его найти.")

    taken = _biggest(pieces, -1)  # the biggest piece of yours the other side wins
    if better:
        gain, piece = line_gain(board, [better, *better_line], LINE_PLIES + 1)
        if piece is not None and gain >= MIN_MATERIAL and gain - net >= MIN_MATERIAL:
            san = board.san(chess.Move.from_uci(better))
            return "missed_win", t(f"Twin +200's {san} wins {who[0]}'s {_name(piece)}.",
                                   f"Двойник +200 играет {san} и выигрывает {PIECES[_name(piece)].acc}.")
    gain, piece = line_gain(board, best_line, LINE_PLIES + 1)
    if piece is not None and gain >= MIN_MATERIAL and gain - net >= MIN_MATERIAL:
        return "missed_win", t(f"There was a way to win {who[0]}'s {_name(piece)} here. Try to find it.",
                               f"Здесь можно было выиграть {PIECES[_name(piece)].acc} {who[2]}. Попробуй найти как.")

    if lost >= MIN_MATERIAL and taken is not None:
        return "loses_material", t(f"This loses your {_name(taken)} within a few moves.",
                                   f"Из-за этого хода ты скоро теряешь {PIECES[_name(taken)].acc}.")

    w0, w1 = round(win_chances(cp_before, rating)), round(win_chances(cp_after, rating))
    if w0 >= 70:
        if w1 < 70:
            return "worse", t(f"This threw away most of your advantage ({w0}% → {w1}%).",
                              f"Этот ход отдаёт почти всё твоё преимущество ({w0}% → {w1}%).")
        return "worse", t(f"This gave away some of your advantage ({w0}% → {w1}%).",
                          f"Этот ход отдаёт часть твоего преимущества ({w0}% → {w1}%).")
    if w0 >= 40:
        if w1 >= 40:
            return "worse", t(f"This made the game harder for you ({w0}% → {w1}%).",
                              f"После этого хода играть стало труднее ({w0}% → {w1}%).")
        return "worse", t("This turned an even game into a hard one.", "После этого хода равная игра стала трудной.")
    return "worse", t("This made a difficult position worse.", "После этого хода трудная позиция стала ещё хуже.")

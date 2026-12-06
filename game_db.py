"""Адаптеры между существующими движками и SQLite-слоем.

Важно: этот файл ничего не меняет в `engine/` и `checkers.py`. Он только
импортирует их и записывает партии/ходы через `db.py`.

Использование:

    import db, game_db

    conn = db.connect("data/morris.db")
    user_id = db.get_or_create_user(conn, "alice")
    mode_id = db.get_game_mode(conn, "pvp")["id"]

    recorder = game_db.MorrisRecorder(conn, user_id, mode_id)
    recorder.apply(("put", 0, None))
    recorder.apply(("put", 9, None))
    ...
    recorder.finish()

Для шашек:

    recorder = game_db.CheckersRecorder(conn, user_id, mode_id)
    recorder.apply((5, 0, 4, 1))
    ...
"""

from __future__ import annotations

import random
import sys
import time
from pathlib import Path
from typing import Any

# Разрешаем импорт и как `python db.py ...`, и как
# `python -m Kustar_logic_board_games.db ...`.
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import db  # noqa: E402
from engine import morris  # noqa: E402
from checkers import Checkers  # noqa: E402


# ---------------------------------------------------------------------------
# Мельница
# ---------------------------------------------------------------------------
def morris_state_json(state: dict[str, Any]) -> dict[str, Any]:
    return {
        "board": state["board"],
        "turn": state["turn"],
        "hand": state["hand"],
        "moves_count": state["moves_count"],
    }


def morris_player(state: dict[str, Any]) -> str:
    return "white" if state["turn"] == morris.WHITE else "black"


def morris_result(state: dict[str, Any]) -> str | None:
    """Результат с точки зрения белых (человек/пользователь — белые)."""
    winner = morris.winner(state)
    if winner is None:
        return None
    if winner == morris.WHITE:
        return "win"
    if winner == morris.BLACK:
        return "loss"
    return "draw"


def morris_move_parts(move: tuple) -> tuple[int | None, int, int | None, str]:
    """Вернуть (from_pos, to_pos, captured_pos, move_type)."""
    if move[0] == "put":
        return None, int(move[1]), move[2], "place"
    return int(move[1]), int(move[2]), move[3], "move"


class MorrisRecorder:
    """Обёртка над позицией мельницы, которая пишет ходы в БД."""

    def __init__(
        self,
        conn,
        user_id: int,
        game_mode_id: int,
        opponent_name: str = "AI",
        state: dict[str, Any] | None = None,
    ) -> None:
        self.conn = conn
        self.state = state if state is not None else morris.new_game()
        self.game_id = db.create_game(
            conn,
            user_id,
            game_mode_id,
            opponent_name,
            initial_state=morris_state_json(self.state),
        )
        self.plies = 0

    def result(self) -> str | None:
        return morris_result(self.state)

    def apply(self, move: tuple) -> None:
        if not morris.is_legal(self.state, move):
            raise ValueError(f"Недопустимый ход мельницы: {move}")

        player = morris_player(self.state)
        from_pos, to_pos, captured_pos, move_type = morris_move_parts(move)
        self.state = morris.apply_move(self.state, move)
        self.plies += 1

        db.add_move(
            self.conn,
            self.game_id,
            player=player,
            move_type=move_type,
            from_pos=from_pos,
            to_pos=to_pos,
            captured_pos=captured_pos,
            move_text=morris.move_to_text(move),
            board_state=morris_state_json(self.state),
        )

    def finish(self, duration_seconds: int | None = None, force_draw: bool = False) -> str:
        result = self.result()
        if result is None:
            if not force_draw:
                raise ValueError("Партия ещё не закончена")
            result = "draw"

        db.finish_game(
            self.conn,
            self.game_id,
            result,
            duration_seconds=(
                duration_seconds if duration_seconds is not None
                else max(1, self.plies)
            ),
            final_state=morris_state_json(self.state),
        )
        return result


def play_random_morris(
    conn,
    user_id: int,
    game_mode_id: int,
    opponent_name: str = "Random",
    max_plies: int = 400,
    seed: int | None = None,
) -> int:
    """Сыграть случайную партию реальным движком мельницы и сохранить её."""
    rng = random.Random(seed)
    recorder = MorrisRecorder(conn, user_id, game_mode_id, opponent_name)
    started = time.perf_counter()

    while recorder.result() is None and recorder.plies < max_plies:
        legal = morris.legal_moves(recorder.state)
        if not legal:
            break
        recorder.apply(rng.choice(legal))

    elapsed = max(1, int(time.perf_counter() - started))
    recorder.finish(duration_seconds=elapsed, force_draw=True)
    return recorder.game_id


# ---------------------------------------------------------------------------
# Шашки
# ---------------------------------------------------------------------------
def checkers_state_json(game: Checkers) -> dict[str, Any]:
    return {
        "board": [row[:] for row in game.board],
        "current_player": game.current_player,
        "pending_captures": [list(pos) for pos in sorted(game.pending_captures)],
        "continue_from": list(game.continue_from) if game.continue_from else None,
        "is_draw": game.is_draw,
    }


def checkers_player(game: Checkers) -> str:
    return "white" if game.current_player == 1 else "black"


def checkers_result(game: Checkers) -> str | None:
    """Результат с точки зрения белых."""
    winner = game.get_result()
    if winner is None:
        return None
    if winner == 1:
        return "win"
    if winner == -1:
        return "loss"
    return "draw"


def checkers_capture_pos(game: Checkers, move: tuple[int, int, int, int]) -> int | None:
    """Позиция снимаемой шашки для хода-взятия (0..63) или None."""
    from_row, from_col, to_row, to_col = move
    if abs(to_row - from_row) != 2 and abs(to_col - from_col) != 2:
        return None

    piece = game.board[from_row][from_col]

    if abs(piece) == 1:
        row = (from_row + to_row) // 2
        col = (from_col + to_col) // 2
        return row * 8 + col

    target = game.damka_capture(from_row, from_col, to_row, to_col)
    if target is None:
        return None
    return target[0] * 8 + target[1]


def checkers_move_text(move: tuple[int, int, int, int], captured_pos: int | None) -> str:
    from_row, from_col, to_row, to_col = move
    text = f"{from_row * 8 + from_col}-{to_row * 8 + to_col}"
    if captured_pos is not None:
        text += f"x{captured_pos}"
    return text


class CheckersRecorder:
    """Обёртка над Checkers, которая пишет ходы в БД."""

    def __init__(
        self,
        conn,
        user_id: int,
        game_mode_id: int,
        opponent_name: str = "AI",
        game: Checkers | None = None,
    ) -> None:
        self.conn = conn
        self.game = game if game is not None else Checkers()
        self.game_id = db.create_game(
            conn,
            user_id,
            game_mode_id,
            opponent_name,
            initial_state=checkers_state_json(self.game),
        )
        self.plies = 0

    def result(self) -> str | None:
        return checkers_result(self.game)

    def apply(self, move: tuple[int, int, int, int]) -> None:
        if move not in self.game.get_legal_moves():
            raise ValueError(f"Недопустимый ход шашек: {move}")

        player = checkers_player(self.game)
        captured_pos = checkers_capture_pos(self.game, move)
        move_type = "capture" if captured_pos is not None else "move"
        text = checkers_move_text(move, captured_pos)

        if not self.game.make_move(*move):
            raise ValueError(f"Движок отклонил ход шашек: {move}")

        self.plies += 1
        db.add_move(
            self.conn,
            self.game_id,
            player=player,
            move_type=move_type,
            from_pos=move[0] * 8 + move[1],
            to_pos=move[2] * 8 + move[3],
            captured_pos=captured_pos,
            move_text=text,
            board_state=checkers_state_json(self.game),
        )

    def finish(self, duration_seconds: int | None = None, force_draw: bool = False) -> str:
        result = self.result()
        if result is None:
            if not force_draw:
                raise ValueError("Партия ещё не закончена")
            result = "draw"

        db.finish_game(
            self.conn,
            self.game_id,
            result,
            duration_seconds=(
                duration_seconds if duration_seconds is not None
                else max(1, self.plies)
            ),
            final_state=checkers_state_json(self.game),
        )
        return result


def play_random_checkers(
    conn,
    user_id: int,
    game_mode_id: int,
    opponent_name: str = "Random",
    max_plies: int = 400,
    seed: int | None = None,
) -> int:
    """Сыграть случайную партию реальным движком шашек и сохранить её."""
    rng = random.Random(seed)
    recorder = CheckersRecorder(conn, user_id, game_mode_id, opponent_name)
    started = time.perf_counter()

    while recorder.result() is None and recorder.plies < max_plies:
        legal = recorder.game.get_legal_moves()
        if not legal:
            break
        recorder.apply(rng.choice(legal))

    elapsed = max(1, int(time.perf_counter() - started))
    recorder.finish(duration_seconds=elapsed, force_draw=True)
    return recorder.game_id

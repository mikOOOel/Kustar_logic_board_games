#!/usr/bin/env python3
"""SQLite-слой проекта Kustar_logic_board_games.

База данных добавляется поверх существующих движков и не меняет их код:

    data/morris.db     — мельница  (engine/morris*.py)
    data/checkers.db   — шашки     (checkers.py)

Примеры:
    python db.py init --game all
    python db.py stats --game all
    python db.py history --game morris --game-id 1
    python db.py demo --game morris
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any, Iterable

# Windows console часто использует cp1252 — принудительно выводим UTF-8.
if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"

GAMES = ("morris", "checkers")
GAME_TITLES = {"morris": "Мельница", "checkers": "Шашки"}
DEFAULT_DB_PATHS = {game: DATA_DIR / f"{game}.db" for game in GAMES}


# ---------------------------------------------------------------------------
# Подключение и инициализация
# ---------------------------------------------------------------------------
def connect(db_path: str | Path) -> sqlite3.Connection:
    """Открыть соединение с включёнными внешними ключами."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def db_path_for(game: str, db_path: str | Path | None = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    if game not in DEFAULT_DB_PATHS:
        raise ValueError(f"Unknown game: {game}")
    return DEFAULT_DB_PATHS[game]


def init_db(
    game: str,
    db_path: str | Path | None = None,
    *,
    seed: bool = True,
    reset: bool = True,
) -> Path:
    """Создать (или пересоздать) базу, применить схему и демо-данные."""
    path = db_path_for(game, db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    if path.exists() and not reset:
        return path
    if reset and path.exists():
        path.unlink()

    conn = connect(path)
    try:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        if seed:
            seed_path = BASE_DIR / "database" / f"seed_{game}.sql"
            if seed_path.exists():
                conn.executescript(seed_path.read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()
    return path


# ---------------------------------------------------------------------------
# JSON-поля
# ---------------------------------------------------------------------------
def _to_json(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _from_json(value: Any) -> Any:
    if value is None or value == "":
        return value
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def _decode_game_row(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    data = dict(row)
    for key in ("initial_state", "final_state"):
        if key in data:
            data[key] = _from_json(data[key])
    return data


def _decode_move_row(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    if "board_state" in data:
        data["board_state"] = _from_json(data["board_state"])
    return data


# ---------------------------------------------------------------------------
# Пользователи и режимы
# ---------------------------------------------------------------------------
def create_user(
    conn: sqlite3.Connection,
    username: str,
    display_name: str | None = None,
) -> int:
    with conn:
        cur = conn.execute(
            "INSERT INTO users (username, display_name) VALUES (?, ?)",
            (username, display_name),
        )
    return int(cur.lastrowid)


def get_user(conn: sqlite3.Connection, username: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()
    return dict(row) if row else None


def get_or_create_user(
    conn: sqlite3.Connection,
    username: str,
    display_name: str | None = None,
) -> int:
    row = conn.execute(
        "SELECT id FROM users WHERE username = ?", (username,)
    ).fetchone()
    if row is not None:
        return int(row["id"])
    return create_user(conn, username, display_name)


def list_users(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, username, display_name, created_at, last_seen_at "
        "FROM users ORDER BY id"
    ).fetchall()
    return [dict(row) for row in rows]


def list_game_modes(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, code, name, description, is_active "
        "FROM game_modes ORDER BY id"
    ).fetchall()
    return [dict(row) for row in rows]


def get_game_mode(conn: sqlite3.Connection, code: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM game_modes WHERE code = ?", (code,)
    ).fetchone()
    return dict(row) if row else None


def create_game_mode(
    conn: sqlite3.Connection,
    code: str,
    name: str,
    description: str | None = None,
) -> int:
    with conn:
        cur = conn.execute(
            "INSERT INTO game_modes (code, name, description) VALUES (?, ?, ?)",
            (code, name, description),
        )
    return int(cur.lastrowid)


# ---------------------------------------------------------------------------
# Партии и ходы
# ---------------------------------------------------------------------------
def create_game(
    conn: sqlite3.Connection,
    user_id: int,
    game_mode_id: int,
    opponent_name: str = "AI",
    initial_state: Any = None,
) -> int:
    with conn:
        cur = conn.execute(
            """
            INSERT INTO games (user_id, game_mode_id, opponent_name, initial_state)
            VALUES (?, ?, ?, ?)
            """,
            (user_id, game_mode_id, opponent_name, _to_json(initial_state)),
        )
    return int(cur.lastrowid)


def add_move(
    conn: sqlite3.Connection,
    game_id: int,
    player: str,
    move_type: str = "move",
    from_pos: int | None = None,
    to_pos: int | None = None,
    captured_pos: int | None = None,
    move_text: str | None = None,
    board_state: Any = None,
) -> int:
    """Добавить ход в историю партии и вернуть номер полухода."""
    row = conn.execute(
        "SELECT COALESCE(MAX(ply), 0) + 1 AS next_ply FROM moves WHERE game_id = ?",
        (game_id,),
    ).fetchone()
    ply = int(row["next_ply"])

    with conn:
        conn.execute(
            """
            INSERT INTO moves
                (game_id, ply, player, move_type, from_pos, to_pos,
                 captured_pos, move_text, board_state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                game_id,
                ply,
                player,
                move_type,
                from_pos,
                to_pos,
                captured_pos,
                move_text,
                _to_json(board_state),
            ),
        )
    return ply


def finish_game(
    conn: sqlite3.Connection,
    game_id: int,
    result: str,
    duration_seconds: int | None = None,
    final_state: Any = None,
) -> None:
    if result not in ("win", "loss", "draw"):
        raise ValueError("result must be 'win', 'loss' or 'draw'")

    with conn:
        cur = conn.execute(
            """
            UPDATE games
               SET status = 'finished',
                   result = ?,
                   finished_at = COALESCE(
                       finished_at,
                       strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                   ),
                   duration_seconds = COALESCE(
                       ?,
                       duration_seconds,
                       CAST((julianday('now') - julianday(started_at)) * 86400 AS INTEGER)
                   ),
                   final_state = COALESCE(?, final_state)
             WHERE id = ?
            """,
            (result, duration_seconds, _to_json(final_state), game_id),
        )
    if cur.rowcount == 0:
        raise KeyError(f"Game {game_id} not found")


def abandon_game(conn: sqlite3.Connection, game_id: int) -> None:
    with conn:
        conn.execute(
            "UPDATE games SET status = 'abandoned' WHERE id = ?", (game_id,)
        )


def save_game(
    conn: sqlite3.Connection,
    user_id: int,
    game_mode_id: int,
    moves: Iterable[dict[str, Any]],
    result: str | None = None,
    *,
    opponent_name: str = "AI",
    duration_seconds: int | None = None,
    initial_state: Any = None,
    final_state: Any = None,
) -> int:
    """Сохранить партию целиком (ходы + результат) и вернуть её id."""
    game_id = create_game(
        conn, user_id, game_mode_id, opponent_name, initial_state=initial_state
    )
    for move in moves:
        add_move(
            conn,
            game_id,
            player=move["player"],
            move_type=move.get("move_type", "move"),
            from_pos=move.get("from_pos"),
            to_pos=move.get("to_pos"),
            captured_pos=move.get("captured_pos"),
            move_text=move.get("move_text"),
            board_state=move.get("board_state"),
        )
    if result is not None:
        finish_game(conn, game_id, result, duration_seconds, final_state)
    return game_id


def load_game(conn: sqlite3.Connection, game_id: int) -> dict[str, Any] | None:
    """Загрузить партию вместе с полной историей ходов."""
    game_row = conn.execute(
        """
        SELECT g.*, u.username, gm.code AS mode_code, gm.name AS mode_name
          FROM games g
          JOIN users u       ON u.id = g.user_id
          JOIN game_modes gm ON gm.id = g.game_mode_id
         WHERE g.id = ?
        """,
        (game_id,),
    ).fetchone()
    if game_row is None:
        return None

    move_rows = conn.execute(
        "SELECT * FROM moves WHERE game_id = ? ORDER BY ply", (game_id,)
    ).fetchall()

    return {
        "game": _decode_game_row(game_row),
        "moves": [_decode_move_row(row) for row in move_rows],
    }


def get_move_history(
    conn: sqlite3.Connection, game_id: int
) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM moves WHERE game_id = ? ORDER BY ply", (game_id,)
    ).fetchall()
    return [_decode_move_row(row) for row in rows]


def list_games(conn: sqlite3.Connection, limit: int = 50) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM v_game_history ORDER BY started_at DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# Эксперименты
# ---------------------------------------------------------------------------
def create_model(
    conn: sqlite3.Connection,
    name: str,
    algorithm: str,
    version: str = "1.0",
    parameters: Any = None,
) -> int:
    with conn:
        cur = conn.execute(
            """
            INSERT INTO models (name, algorithm, version, parameters)
            VALUES (?, ?, ?, ?)
            """,
            (name, algorithm, version, _to_json(parameters)),
        )
    return int(cur.lastrowid)


def create_experiment(
    conn: sqlite3.Connection,
    model_id: int,
    name: str,
    notes: str | None = None,
) -> int:
    with conn:
        cur = conn.execute(
            "INSERT INTO experiments (model_id, name, notes) VALUES (?, ?, ?)",
            (model_id, name, notes),
        )
    return int(cur.lastrowid)


def finish_experiment(conn: sqlite3.Connection, experiment_id: int) -> None:
    with conn:
        conn.execute(
            """
            UPDATE experiments
               SET status = 'finished',
                   finished_at = COALESCE(
                       finished_at,
                       strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
                   )
             WHERE id = ?
            """,
            (experiment_id,),
        )


def record_experiment_result(
    conn: sqlite3.Connection,
    experiment_id: int,
    game_id: int,
    result: str,
    duration_seconds: int,
    score: int = 0,
) -> int:
    if result not in ("win", "loss", "draw"):
        raise ValueError("result must be 'win', 'loss' or 'draw'")
    with conn:
        cur = conn.execute(
            """
            INSERT INTO experiment_results
                (experiment_id, game_id, result, duration_seconds, score)
            VALUES (?, ?, ?, ?, ?)
            """,
            (experiment_id, game_id, result, duration_seconds, score),
        )
    return int(cur.lastrowid)


# ---------------------------------------------------------------------------
# Статистика
# ---------------------------------------------------------------------------
def user_stats(
    conn: sqlite3.Connection, user_id: int | None = None
) -> list[dict[str, Any]]:
    sql = "SELECT * FROM v_user_stats"
    params: list[Any] = []
    if user_id is not None:
        sql += " WHERE user_id = ?"
        params.append(user_id)
    sql += " ORDER BY wins DESC, win_rate_pct DESC, games_total DESC"
    return [dict(row) for row in conn.execute(sql, params)]


def leaderboard(conn: sqlite3.Connection, limit: int = 10) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM v_leaderboard ORDER BY rating_place LIMIT ?", (limit,)
    ).fetchall()
    return [dict(row) for row in rows]


def game_mode_stats(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM v_game_mode_stats ORDER BY games_total DESC"
    ).fetchall()
    return [dict(row) for row in rows]


def model_stats(
    conn: sqlite3.Connection, model_id: int | None = None
) -> list[dict[str, Any]]:
    sql = "SELECT * FROM v_model_stats"
    params: list[Any] = []
    if model_id is not None:
        sql += " WHERE model_id = ?"
        params.append(model_id)
    sql += " ORDER BY win_rate_pct DESC, games_total DESC"
    return [dict(row) for row in conn.execute(sql, params)]


def experiment_summary(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM v_experiment_summary ORDER BY experiment_id"
    ).fetchall()
    return [dict(row) for row in rows]


# ---------------------------------------------------------------------------
# Демонстрация: случайная самоигра реального движка + сохранение в БД
# ---------------------------------------------------------------------------
def run_demo(game: str, db_path: str | Path | None = None) -> int:
    path = db_path_for(game, db_path)
    if not path.exists():
        init_db(game, path)

    # Импортируем адаптеры только здесь, чтобы db.py оставался независимым от игр.
    # Добавляем корень проекта в sys.path, чтобы работали оба варианта запуска:
    #   python db.py demo --game morris
    #   python -m Kustar_logic_board_games.db demo --game morris
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))
    try:
        if __package__:
            from . import game_db
        else:
            import game_db
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Не найден game_db.py — адаптеры движков отсутствуют") from exc

    conn = connect(path)
    try:
        user_id = get_or_create_user(conn, "demo_user", "Демо-пользователь")
        mode = get_game_mode(conn, "self_play")
        if mode is None:
            raise RuntimeError("В базе нет режима 'self_play'. Выполните python db.py init --game all")

        if game == "morris":
            game_id = game_db.play_random_morris(
                conn, user_id, int(mode["id"]), opponent_name="Random Morris"
            )
        elif game == "checkers":
            game_id = game_db.play_random_checkers(
                conn, user_id, int(mode["id"]), opponent_name="Random Checkers"
            )
        else:
            raise ValueError(f"Unknown game: {game}")

        loaded = load_game(conn, game_id)
        if loaded is None:
            raise RuntimeError("Сохранённая партия не загрузилась")

        print(f"Игра: {GAME_TITLES[game]}")
        print(f"База: {path}")
        print(f"Сохранена партия #{game_id} для {loaded['game']['username']}")
        print(f"Результат: {loaded['game']['result']}, "
              f"длительность: {loaded['game']['duration_seconds']} с")
        print("История ходов:")
        for move in loaded["moves"]:
            print(
                f"  {move['ply']:>2}. {move['player']:<5} "
                f"{move['move_type']:<7} {move['move_text'] or ''}"
            )
        return game_id
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _print_rows(title: str, rows: list[dict[str, Any]], columns: list[str]) -> None:
    print(f"\n{title}")
    if not rows:
        print("  (нет данных)")
        return

    widths = {col: len(col) for col in columns}
    for row in rows:
        for col in columns:
            widths[col] = max(widths[col], len(str(row.get(col, ""))))

    header = "  ".join(str(col).ljust(widths[col]) for col in columns)
    print("  " + header)
    print("  " + "-" * len(header))
    for row in rows:
        print("  " + "  ".join(str(row.get(col, "")).ljust(widths[col]) for col in columns))


def _open_for_game(game: str, db_path: str | Path | None) -> sqlite3.Connection:
    path = db_path_for(game, db_path)
    if not path.exists():
        print(f"База {path} не найдена. Сначала выполните: python db.py init --game {game}")
        raise SystemExit(1)
    return connect(path)


def _cmd_init(args: argparse.Namespace) -> None:
    games = GAMES if args.game == "all" else (args.game,)
    for game in games:
        path = init_db(game, args.db, seed=not args.no_seed, reset=not args.keep)
        print(f"OK: {GAME_TITLES[game]:<8} -> {path}")


def _cmd_stats(args: argparse.Namespace) -> None:
    games = GAMES if args.game == "all" else (args.game,)
    for game in games:
        conn = _open_for_game(game, args.db)
        try:
            print(f"\n===== {GAME_TITLES[game]} ({db_path_for(game, args.db)}) =====")
            _print_rows(
                "Рейтинг игроков",
                leaderboard(conn),
                ["rating_place", "username", "games_total", "wins", "losses",
                 "draws", "win_rate_pct", "avg_duration_seconds"],
            )
            _print_rows(
                "Статистика по режимам",
                game_mode_stats(conn),
                ["code", "name", "games_total", "wins", "losses", "draws",
                 "avg_duration_seconds"],
            )
            _print_rows(
                "Статистика моделей",
                model_stats(conn),
                ["model_name", "algorithm", "games_total", "wins", "losses",
                 "draws", "win_rate_pct", "avg_duration_seconds", "total_score"],
            )
            _print_rows(
                "Эксперименты",
                experiment_summary(conn),
                ["experiment_name", "model_name", "games_total", "wins",
                 "losses", "draws", "avg_duration_seconds"],
            )
        finally:
            conn.close()


def _cmd_history(args: argparse.Namespace) -> None:
    if args.game == "all":
        print("Укажите игру: --game morris или --game checkers")
        raise SystemExit(1)
    conn = _open_for_game(args.game, args.db)
    try:
        loaded = load_game(conn, args.game_id)
        if loaded is None:
            print(f"Партия #{args.game_id} не найдена")
            raise SystemExit(1)
        game = loaded["game"]
        print(f"Партия #{game['id']} — {game['username']} против {game['opponent_name']}")
        print(f"Режим: {game['mode_name']}, статус: {game['status']}, "
              f"результат: {game['result']}, длительность: {game['duration_seconds']} с")
        _print_rows(
            "История ходов",
            loaded["moves"],
            ["ply", "player", "move_type", "from_pos", "to_pos",
             "captured_pos", "move_text", "board_state"],
        )
    finally:
        conn.close()


def _cmd_users(args: argparse.Namespace) -> None:
    games = GAMES if args.game == "all" else (args.game,)
    for game in games:
        conn = _open_for_game(game, args.db)
        try:
            _print_rows(
                f"Пользователи ({GAME_TITLES[game]})",
                user_stats(conn),
                ["user_id", "username", "games_total", "wins", "losses", "draws",
                 "win_rate_pct", "avg_duration_seconds"],
            )
        finally:
            conn.close()


def _cmd_games(args: argparse.Namespace) -> None:
    games = GAMES if args.game == "all" else (args.game,)
    for game in games:
        conn = _open_for_game(game, args.db)
        try:
            _print_rows(
                f"Партии ({GAME_TITLES[game]})",
                list_games(conn, args.limit),
                ["game_id", "username", "mode_code", "opponent_name", "status",
                 "result", "duration_seconds", "moves_count"],
            )
        finally:
            conn.close()


def _cmd_demo(args: argparse.Namespace) -> None:
    if args.game == "all":
        print("Укажите игру: --game morris или --game checkers")
        raise SystemExit(1)
    run_demo(args.game, args.db)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="База данных партий для мельницы и шашек (SQLite)"
    )

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--game",
        choices=(*GAMES, "all"),
        default="all",
        help="какая игра/какие базы использовать (по умолчанию all)",
    )
    common.add_argument("--db", type=Path, default=None, help="путь к файлу БД")

    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser(
        "init", parents=[common], help="создать базы и загрузить демо-данные"
    )
    p_init.add_argument("--no-seed", action="store_true", help="без демо-данных")
    p_init.add_argument("--keep", action="store_true", help="не удалять существующий файл")
    p_init.set_defaults(func=_cmd_init)

    p_stats = sub.add_parser(
        "stats", parents=[common], help="показать рейтинг и статистику"
    )
    p_stats.set_defaults(func=_cmd_stats)

    p_hist = sub.add_parser(
        "history", parents=[common], help="загрузить партию и показать ходы"
    )
    p_hist.add_argument("--game-id", type=int, required=True)
    p_hist.set_defaults(func=_cmd_history)

    p_users = sub.add_parser(
        "users", parents=[common], help="показать статистику пользователей"
    )
    p_users.set_defaults(func=_cmd_users)

    p_games = sub.add_parser(
        "games", parents=[common], help="показать список партий"
    )
    p_games.add_argument("--limit", type=int, default=50)
    p_games.set_defaults(func=_cmd_games)

    p_demo = sub.add_parser(
        "demo", parents=[common], help="сыграть случайную партию движком и сохранить её"
    )
    p_demo.set_defaults(func=_cmd_demo)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.game == "all" and args.db is not None:
        parser.error("--db можно использовать только с --game morris или --game checkers")
    args.func(args)


if __name__ == "__main__":
    main()

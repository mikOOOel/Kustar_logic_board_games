# SQLite-хранилище приложения: аккаунты, партии и статистика.

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

import games_vvs.database.db as db

CHECKERS = "checkers"
MILL = "mill"

DB_GAME = {CHECKERS: "checkers", MILL: "morris"}
GAME_TITLES = {CHECKERS: "Шашки", MILL: "Мельница"}

GUEST_NAME = "guest"
GUEST_DISPLAY = "Гость"
APP_MARKER = '"app":"kustar"'

MODES = (
    ("pvp", "Вдвоём", "Два игрока за одним устройством"),
    ("human_white", "Человек белыми", "Человек играет белыми против компьютера"),
    ("human_black", "Человек чёрными", "Человек играет чёрными против компьютера"),
    ("ai_easy", "ИИ: лёгкий", "Глубина поиска 2"),
    ("ai_hard", "ИИ: сложный", "Глубина поиска 6"),
    ("self_play", "Самоигра", "Автоматическая партия движка"),
)


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def seconds_between(start: str | None, finish: datetime | None = None) -> int:
    started = parse_iso(start)
    if started is None:
        return 1
    finish = finish or datetime.now(timezone.utc)
    return max(1, int((finish - started).total_seconds()))


def _connect(game: str) -> sqlite3.Connection:
    if game not in DB_GAME:
        raise ValueError(f"Unknown game: {game}")

    db_game = DB_GAME[game]
    path = db.db_path_for(db_game)
    if not path.exists():
        db.init_db(db_game, path, seed=True)

    conn = db.connect(path)
    _migrate(conn)
    _ensure_modes(conn)
    return conn


def _migrate(conn: sqlite3.Connection) -> None:
    columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(users)")
    }
    if "password_hash" not in columns:
        with conn:
            conn.execute("ALTER TABLE users ADD COLUMN password_hash TEXT")


def _ensure_modes(conn: sqlite3.Connection) -> None:
    existing = {
        row["code"] for row in conn.execute("SELECT code FROM game_modes")
    }
    missing = [mode for mode in MODES if mode[0] not in existing]
    if not missing:
        return
    with conn:
        for code, name, description in missing:
            conn.execute(
                "INSERT INTO game_modes (code, name, description) "
                "VALUES (?, ?, ?)",
                (code, name, description),
            )


def _normalize_name(username: str | None) -> str:
    name = (username or "").strip()
    return name or GUEST_NAME


def _user_row(conn: sqlite3.Connection, username: str):
    return conn.execute(
        "SELECT * FROM users WHERE username = ?", (username,)
    ).fetchone()


def _create_user(
    conn: sqlite3.Connection,
    username: str,
    display_name: str | None = None,
    password_hash: str | None = None,
) -> int:
    with conn:
        cur = conn.execute(
            "INSERT INTO users (username, display_name, password_hash) "
            "VALUES (?, ?, ?)",
            (username, display_name, password_hash),
        )
    return int(cur.lastrowid)


def ensure_user(username: str | None) -> str:
    """Создать служебную запись пользователя в обеих базах и вернуть имя."""
    name = _normalize_name(username)
    display = GUEST_DISPLAY if name == GUEST_NAME else None

    for game in DB_GAME:
        conn = _connect(game)
        try:
            if _user_row(conn, name) is None:
                _create_user(conn, name, display)
        finally:
            conn.close()
    return name


def register(
    username: str,
    password: str,
    display_name: str | None = None,
) -> tuple[bool, str]:
    name = (username or "").strip()
    if not name:
        return False, "Введите имя игрока."
    if len(name) < 2 or len(name) > 32:
        return False, "Имя игрока должно быть от 2 до 32 символов."
    if name.casefold() in {"guest", "гость"}:
        return False, "Это имя зарезервировано системой."
    if len(password) < 4:
        return False, "Пароль должен быть не короче 4 символов."

    password_hash = hash_password(password)
    connections: list[sqlite3.Connection] = []
    try:
        for game in DB_GAME:
            connections.append(_connect(game))

        rows = [_user_row(conn, name) for conn in connections]
        for row in rows:
            if row is not None and row["password_hash"]:
                return False, "Игрок с таким именем уже существует."

        for conn, row in zip(connections, rows):
            if row is None:
                conn.execute(
                    "INSERT INTO users (username, display_name, password_hash) "
                    "VALUES (?, ?, ?)",
                    (name, display_name or name, password_hash),
                )
            else:
                conn.execute(
                    "UPDATE users SET password_hash = ?, "
                    "display_name = COALESCE(display_name, ?) WHERE id = ?",
                    (password_hash, display_name or name, row["id"]),
                )
        for conn in connections:
            conn.commit()
        return True, ""
    except sqlite3.Error as exc:
        for conn in connections:
            conn.rollback()
        return False, f"Не удалось создать аккаунт: {exc}"
    finally:
        for conn in connections:
            conn.close()


def login(username: str, password: str) -> tuple[bool, str]:
    name = (username or "").strip()
    if not name or not password:
        return False, "Введите имя и пароль."

    password_hash = hash_password(password)
    connections: list[sqlite3.Connection] = []
    try:
        for game in DB_GAME:
            connections.append(_connect(game))

        rows = [_user_row(conn, name) for conn in connections]
        existing = [row for row in rows if row is not None]
        if not existing:
            return False, "Игрок с таким именем не найден."

        stored = [row["password_hash"] for row in existing if row["password_hash"]]
        if not stored:
            return False, "У этого аккаунта ещё нет пароля. Зарегистрируйте его."
        if any(value != password_hash for value in stored):
            return False, "Неверный пароль."

        display = next(
            (row["display_name"] for row in existing if row["display_name"]),
            name,
        )
        for conn, row in zip(connections, rows):
            if row is None:
                conn.execute(
                    "INSERT INTO users (username, display_name, password_hash) "
                    "VALUES (?, ?, ?)",
                    (name, display, password_hash),
                )
            else:
                conn.execute(
                    "UPDATE users SET last_seen_at = ?, "
                    "password_hash = COALESCE(password_hash, ?) WHERE id = ?",
                    (now_iso(), password_hash, row["id"]),
                )
        for conn in connections:
            conn.commit()
        return True, ""
    except sqlite3.Error as exc:
        for conn in connections:
            conn.rollback()
        return False, f"Не удалось войти: {exc}"
    finally:
        for conn in connections:
            conn.close()


def claim_guest_saves(username: str | None) -> int:
    """Передать незавершённые гостевые сохранения вошедшему игроку."""
    name = _normalize_name(username)
    if name == GUEST_NAME:
        return 0

    total = 0
    for game in DB_GAME:
        conn = _connect(game)
        try:
            guest = _user_row(conn, GUEST_NAME)
            target = _user_row(conn, name)
            if guest is None or target is None:
                continue
            with conn:
                cur = conn.execute(
                    """
                    UPDATE games
                       SET user_id = ?
                     WHERE user_id = ?
                       AND status = 'in_progress'
                       AND initial_state LIKE ?
                    """,
                    (target["id"], guest["id"], f"%{APP_MARKER}%"),
                )
                total += int(cur.rowcount)
        finally:
            conn.close()
    return total


def user_stats(username: str | None, game: str) -> dict[str, Any]:
    empty = {
        "username": _normalize_name(username),
        "games_total": 0,
        "wins": 0,
        "losses": 0,
        "draws": 0,
        "win_rate_pct": 0.0,
        "avg_duration_seconds": 0.0,
        "total_duration_seconds": 0,
        "last_played_at": None,
    }
    if not username:
        return empty

    conn = _connect(game)
    try:
        row = conn.execute(
            "SELECT * FROM v_user_stats WHERE username = ?",
            ((username or "").strip(),),
        ).fetchone()
        if row is None:
            return empty
        data = dict(row)
        for key, value in empty.items():
            data.setdefault(key, value)
        if data.get("win_rate_pct") is None:
            data["win_rate_pct"] = 0.0
        if data.get("avg_duration_seconds") is None:
            data["avg_duration_seconds"] = 0.0
        return data
    finally:
        conn.close()


def leaderboard(game: str, limit: int = 10) -> list[dict[str, Any]]:
    conn = _connect(game)
    try:
        rows = conn.execute(
            "SELECT * FROM v_leaderboard ORDER BY rating_place LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def wins(username: str | None, game: str) -> int:
    return int(user_stats(username, game)["wins"])


def save_session(
    game: str,
    username: str | None,
    snapshot: dict[str, Any],
    moves: list[dict[str, Any]],
    mode_code: str = "pvp",
    opponent_name: str = "Игрок 2",
    result: str | None = None,
    session_id: int | None = None,
    started_at: str | None = None,
    duration_seconds: int | None = None,
) -> int:
    """Создать или обновить сохранённую партию и вернуть её id."""
    if result is not None and result not in ("win", "loss", "draw"):
        raise ValueError("result must be 'win', 'loss' or 'draw'")

    name = ensure_user(username)
    conn = _connect(game)
    try:
        user_id = int(_user_row(conn, name)["id"])
        mode_row = conn.execute(
            "SELECT id FROM game_modes WHERE code = ?", (mode_code,)
        ).fetchone()
        if mode_row is None:
            mode_row = conn.execute(
                "SELECT id FROM game_modes WHERE code = 'pvp'"
            ).fetchone()
        mode_id = int(mode_row["id"])

        snapshot_json = json.dumps(
            snapshot, ensure_ascii=False, separators=(",", ":")
        )
        completed = result is not None
        status = "finished" if completed else "in_progress"
        final_json = snapshot_json if completed else None
        finish = now_iso() if completed else None

        started = (
            started_at
            or snapshot.get("started_at")
            or now_iso()
        )
        if duration_seconds is None and completed:
            duration_seconds = seconds_between(started)
        if completed:
            duration_seconds = max(1, int(duration_seconds or 1))

        with conn:
            if session_id is not None:
                row = conn.execute(
                    "SELECT id, user_id FROM games WHERE id = ?", (session_id,)
                ).fetchone()
                if row is not None and int(row["user_id"]) == user_id:
                    conn.execute(
                        """
                        UPDATE games
                           SET game_mode_id = ?,
                               opponent_name = ?,
                               status = ?,
                               result = ?,
                               finished_at = ?,
                               duration_seconds = ?,
                               initial_state = ?,
                               final_state = ?
                         WHERE id = ?
                        """,
                        (
                            mode_id,
                            opponent_name,
                            status,
                            result,
                            finish,
                            duration_seconds if completed else None,
                            snapshot_json,
                            final_json,
                            session_id,
                        ),
                    )
                    conn.execute(
                        "DELETE FROM moves WHERE game_id = ?", (session_id,)
                    )
                else:
                    session_id = None

            if session_id is None:
                cur = conn.execute(
                    """
                    INSERT INTO games
                        (user_id, game_mode_id, opponent_name, status, result,
                         started_at, finished_at, duration_seconds,
                         initial_state, final_state)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        mode_id,
                        opponent_name,
                        status,
                        result,
                        started,
                        finish,
                        duration_seconds if completed else None,
                        snapshot_json,
                        final_json,
                    ),
                )
                session_id = int(cur.lastrowid)

            for ply, move in enumerate(moves, start=1):
                board_state = move.get("board_state")
                board_json = (
                    json.dumps(
                        board_state,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                    if board_state is not None
                    else None
                )
                move_type = move.get("move_type", "move")
                if move_type not in (
                    "place", "move", "capture", "promotion", "special"
                ):
                    move_type = "move"
                player = move.get("player", "white")
                if player not in ("white", "black"):
                    player = "white"
                conn.execute(
                    """
                    INSERT INTO moves
                        (game_id, ply, player, move_type, from_pos, to_pos,
                         captured_pos, move_text, board_state)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        session_id,
                        ply,
                        player,
                        move_type,
                        move.get("from_pos"),
                        move.get("to_pos"),
                        move.get("captured_pos"),
                        move.get("move_text"),
                        board_json,
                    ),
                )

        return int(session_id)
    finally:
        conn.close()


def count_saved(game: str, username: str | None) -> int:
    name = _normalize_name(username)
    conn = _connect(game)
    try:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total
              FROM games g
              JOIN users u ON u.id = g.user_id
             WHERE u.username = ?
               AND g.status = 'in_progress'
               AND g.initial_state LIKE ?
            """,
            (name, f"%{APP_MARKER}%"),
        ).fetchone()
        return int(row["total"])
    finally:
        conn.close()


def latest_saved(game: str, username: str | None) -> dict[str, Any] | None:
    name = _normalize_name(username)
    conn = _connect(game)
    try:
        rows = conn.execute(
            """
            SELECT g.id, g.started_at, g.initial_state, g.final_state
              FROM games g
              JOIN users u ON u.id = g.user_id
             WHERE u.username = ?
               AND g.status = 'in_progress'
               AND g.initial_state LIKE ?
             ORDER BY g.started_at DESC, g.id DESC
            """,
            (name, f"%{APP_MARKER}%"),
        ).fetchall()

        for row in rows:
            raw = row["initial_state"]
            try:
                snapshot = json.loads(raw) if isinstance(raw, str) else raw
            except (TypeError, json.JSONDecodeError):
                continue
            if isinstance(snapshot, dict) and snapshot.get("app") == "kustar":
                return {
                    "id": int(row["id"]),
                    "started_at": row["started_at"],
                    "snapshot": snapshot,
                }
        return None
    finally:
        conn.close()


def clear_saved(game: str, username: str | None) -> int:
    name = _normalize_name(username)
    conn = _connect(game)
    try:
        with conn:
            cur = conn.execute(
                """
                DELETE FROM games
                 WHERE user_id = (SELECT id FROM users WHERE username = ?)
                   AND status = 'in_progress'
                   AND initial_state LIKE ?
                """,
                (name, f"%{APP_MARKER}%"),
            )
        return int(cur.rowcount)
    finally:
        conn.close()

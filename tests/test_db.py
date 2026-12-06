"""Тесты SQLite-слоя. Запуск: python -m unittest discover -s tests -v"""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

# Чтобы тесты работали из любого текущего каталога.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import db  # noqa: E402
import game_db  # noqa: E402


class DatabaseTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)

    def make_db(self, game: str) -> tuple[Path, sqlite3.Connection]:
        path = Path(self._tmp.name) / f"{game}.db"
        db.init_db(game, path, seed=False)
        conn = db.connect(path)
        self.addCleanup(conn.close)
        return path, conn

    def make_user_and_mode(self, conn: sqlite3.Connection) -> tuple[int, int]:
        user_id = db.create_user(conn, "tester", "Тестер")
        mode_id = db.create_game_mode(conn, "pvp", "Вдвоём")
        return user_id, mode_id


class SaveLoadTests(DatabaseTestCase):
    def test_save_load_and_history(self) -> None:
        _, conn = self.make_db("morris")
        user_id, mode_id = self.make_user_and_mode(conn)

        moves = [
            {"player": "white", "move_type": "place", "to_pos": 0,
             "move_text": "a7", "board_state": {"ply": 1}},
            {"player": "black", "move_type": "place", "to_pos": 9,
             "move_text": "d6", "board_state": {"ply": 2}},
        ]
        game_id = db.save_game(
            conn, user_id, mode_id, moves, result="win",
            duration_seconds=120, opponent_name="bob",
        )

        loaded = db.load_game(conn, game_id)
        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded["game"]["username"], "tester")
        self.assertEqual(loaded["game"]["result"], "win")
        self.assertEqual(loaded["game"]["duration_seconds"], 120)
        self.assertEqual([m["ply"] for m in loaded["moves"]], [1, 2])
        self.assertEqual([m["move_text"] for m in loaded["moves"]], ["a7", "d6"])
        self.assertEqual(loaded["moves"][0]["board_state"], {"ply": 1})

        stats = db.user_stats(conn, user_id)
        self.assertEqual(stats[0]["games_total"], 1)
        self.assertEqual(stats[0]["wins"], 1)
        self.assertEqual(stats[0]["avg_duration_seconds"], 120)

    def test_move_ply_is_unique(self) -> None:
        _, conn = self.make_db("morris")
        user_id, mode_id = self.make_user_and_mode(conn)
        game_id = db.create_game(conn, user_id, mode_id)

        db.add_move(conn, game_id, "white", to_pos=0, move_text="a7")
        with self.assertRaises(sqlite3.IntegrityError):
            with conn:
                conn.execute(
                    "INSERT INTO moves (game_id, ply, player, to_pos, move_text) "
                    "VALUES (?, 1, 'black', 9, 'd6')",
                    (game_id,),
                )

    def test_finished_game_requires_result(self) -> None:
        _, conn = self.make_db("morris")
        user_id, mode_id = self.make_user_and_mode(conn)
        game_id = db.create_game(conn, user_id, mode_id)

        with self.assertRaises(sqlite3.IntegrityError):
            with conn:
                conn.execute(
                    "UPDATE games SET status = 'finished' WHERE id = ?", (game_id,)
                )

    def test_foreign_key_is_enforced(self) -> None:
        _, conn = self.make_db("morris")
        _, mode_id = self.make_user_and_mode(conn)
        with self.assertRaises(sqlite3.IntegrityError):
            db.create_game(conn, 9999, mode_id)


class RecorderTests(DatabaseTestCase):
    def test_morris_recorder(self) -> None:
        _, conn = self.make_db("morris")
        user_id, mode_id = self.make_user_and_mode(conn)

        recorder = game_db.MorrisRecorder(conn, user_id, mode_id, "bob")
        recorder.apply(("put", 0, None))
        recorder.apply(("put", 9, None))
        result = recorder.finish(force_draw=True)

        self.assertEqual(result, "draw")
        loaded = db.load_game(conn, recorder.game_id)
        assert loaded is not None
        self.assertEqual(len(loaded["moves"]), 2)
        self.assertEqual(loaded["moves"][0]["move_text"], "a7")
        self.assertEqual(loaded["moves"][0]["player"], "white")
        self.assertEqual(loaded["moves"][1]["player"], "black")

    def test_checkers_recorder(self) -> None:
        _, conn = self.make_db("checkers")
        user_id, mode_id = self.make_user_and_mode(conn)

        recorder = game_db.CheckersRecorder(conn, user_id, mode_id, "bob")
        recorder.apply((5, 0, 4, 1))
        result = recorder.finish(force_draw=True)

        self.assertEqual(result, "draw")
        loaded = db.load_game(conn, recorder.game_id)
        assert loaded is not None
        self.assertEqual(len(loaded["moves"]), 1)
        self.assertEqual(loaded["moves"][0]["player"], "white")
        self.assertEqual(loaded["moves"][0]["move_text"], "40-33")


if __name__ == "__main__":
    unittest.main()

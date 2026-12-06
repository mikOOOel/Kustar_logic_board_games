# Аккаунты и статистика на SQLite-базах мельницы и шашек.

from __future__ import annotations

import games_vvs.database.storage as storage

CHECKERS = storage.CHECKERS
MILL = storage.MILL

GAME_KEYS = (CHECKERS, MILL)


class UserStore:

    def __init__(self):
        self.games = GAME_KEYS

    def register(self, name, password):
        ok, message = storage.register(name, password)
        if ok:
            storage.claim_guest_saves(name)
        return ok, message

    def login(self, name, password):
        ok, message = storage.login(name, password)
        if ok:
            storage.claim_guest_saves(name)
        return ok, message

    def stats(self, name, game):
        return storage.user_stats(name, game)

    def leaderboard(self, game, limit=10):
        return storage.leaderboard(game, limit)

    def wins(self, name, game):
        return storage.wins(name, game)

    def ensure_user(self, name):
        return storage.ensure_user(name)

    def count_saved(self, name, game):
        return storage.count_saved(game, name)

    def latest_saved(self, name, game):
        return storage.latest_saved(game, name)

    def save_session(self, name, game, **kwargs):
        return storage.save_session(game, name, **kwargs)

    def clear_saved(self, name, game):
        return storage.clear_saved(game, name)

    def add_win(self, name, game):
        return self.wins(name, game)

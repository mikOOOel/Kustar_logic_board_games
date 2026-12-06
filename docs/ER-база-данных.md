# ER-диаграмма базы данных

Проект использует **SQLite**. Создаются две независимые базы с одинаковой схемой:

- `data/morris.db` — мельница;
- `data/checkers.db` — шашки.

Схема: `database/schema.sql`. База добавлена поверх существующих движков:
`checkers.py` и файлы `engine/*` не изменяются.

## Mermaid ER-диаграмма

```mermaid
erDiagram
    USERS ||--o{ GAMES : "играет"
    GAME_MODES ||--o{ GAMES : "режим партии"
    GAMES ||--o{ MOVES : "содержит ходы"
    MODELS ||--o{ EXPERIMENTS : "используется в"
    EXPERIMENTS ||--o{ EXPERIMENT_RESULTS : "даёт результаты"
    GAMES ||--o{ EXPERIMENT_RESULTS : "измеряется в"

    USERS {
        INTEGER id PK
        TEXT username UK
        TEXT display_name
        TEXT created_at
        TEXT last_seen_at
    }

    GAME_MODES {
        INTEGER id PK
        TEXT code UK
        TEXT name UK
        TEXT description
        INTEGER is_active
    }

    GAMES {
        INTEGER id PK
        INTEGER user_id FK
        INTEGER game_mode_id FK
        TEXT opponent_name
        TEXT status
        TEXT result
        TEXT started_at
        TEXT finished_at
        INTEGER duration_seconds
        TEXT initial_state
        TEXT final_state
    }

    MOVES {
        INTEGER id PK
        INTEGER game_id FK
        INTEGER ply
        TEXT player
        TEXT move_type
        INTEGER from_pos
        INTEGER to_pos
        INTEGER captured_pos
        TEXT move_text
        TEXT board_state
        TEXT created_at
    }

    MODELS {
        INTEGER id PK
        TEXT name
        TEXT algorithm
        TEXT version
        TEXT parameters
        TEXT created_at
    }

    EXPERIMENTS {
        INTEGER id PK
        INTEGER model_id FK
        TEXT name
        TEXT status
        TEXT started_at
        TEXT finished_at
        TEXT notes
    }

    EXPERIMENT_RESULTS {
        INTEGER id PK
        INTEGER experiment_id FK
        INTEGER game_id FK
        TEXT result
        INTEGER duration_seconds
        INTEGER score
        TEXT created_at
    }
```

## Назначение таблиц

| Таблица | Назначение |
|---|---|
| `users` | профили пользователей |
| `game_modes` | режимы: `pvp`, `human_white`, `human_black`, `ai_easy`, `ai_hard`, `self_play` |
| `games` | партии: игрок, режим, статус, результат, время, длительность, JSON-снимки позиции |
| `moves` | история ходов: номер полухода, игрок, тип, откуда/куда, снятая фишка, текст хода, состояние |
| `models` | модели ИИ: алгоритм, версия, JSON-параметры |
| `experiments` | запуски экспериментов |
| `experiment_results` | результаты отдельных партий эксперимента |

## Ключи и ограничения

- Первичные ключи `id` во всех таблицах.
- Внешние ключи:
  - `games.user_id → users.id` (`ON DELETE CASCADE`);
  - `games.game_mode_id → game_modes.id` (`ON DELETE RESTRICT`);
  - `moves.game_id → games.id` (`ON DELETE CASCADE`);
  - `experiments.model_id → models.id` (`ON DELETE CASCADE`);
  - `experiment_results.experiment_id → experiments.id` (`ON DELETE CASCADE`);
  - `experiment_results.game_id → games.id` (`ON DELETE CASCADE`).
- `UNIQUE (game_id, ply)` — уникальный номер хода внутри партии.
- `UNIQUE (experiment_id, game_id)` — одна партия учитывается в эксперименте один раз.
- `CHECK`:
  - `users.username` — длина 2–32;
  - `games.status ∈ {in_progress, finished, abandoned}`;
  - `games.result ∈ {win, loss, draw}`;
  - завершённая партия обязана иметь результат, время окончания и длительность;
  - `duration_seconds >= 0`, `score >= 0`, `ply >= 1`;
  - `moves.player ∈ {X, O, white, black}`;
  - `moves.move_type ∈ {place, move, capture, promotion, special}`.
- `PRAGMA foreign_keys = ON` в каждом соединении.

## Представления

| View | Содержимое |
|---|---|
| `v_user_stats` | победы, поражения, ничьи, число партий, винрейт, средняя и суммарная длительность |
| `v_leaderboard` | рейтинг через `RANK()` |
| `v_game_mode_stats` | статистика по режимам |
| `v_model_stats` | статистика моделей |
| `v_experiment_summary` | сводка экспериментов |
| `v_game_history` | партии с числом ходов |
| `v_move_history` | история ходов по партиям |

## Сохранение и загрузка

```python
import db, game_db

conn = db.connect("data/morris.db")
user_id = db.get_or_create_user(conn, "alice")
mode_id = db.get_game_mode(conn, "pvp")["id"]

recorder = game_db.MorrisRecorder(conn, user_id, mode_id, "bob")
recorder.apply(("put", 0, None))
recorder.apply(("put", 9, None))
recorder.finish(duration_seconds=120)

loaded = db.load_game(conn, recorder.game_id)
# loaded["game"]  — карточка партии
# loaded["moves"] — ходы по возрастанию ply
```

## Быстрый старт

```bash
python db.py init --game all
python db.py stats --game all
python db.py history --game morris --game-id 1
python db.py demo --game morris
python db.py demo --game checkers
```

SQL-примеры: `database/queries.sql`.

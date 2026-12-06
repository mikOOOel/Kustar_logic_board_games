# База данных

SQLite-база добавлена **поверх существующих движков** и не меняет их код:

| Игра | Движок | Файл БД |
|---|---|---|
| Мельница | `engine/morris*.py` | `data/morris.db` |
| Шашки | `checkers.py` | `data/checkers.db` |

Схема: `database/schema.sql`, одинаковая для обеих баз.

## Таблицы

| Таблица | Назначение |
|---|---|
| `users` | профили пользователей |
| `game_modes` | режимы игры: `pvp`, `human_white`, `human_black`, `ai_easy`, `ai_hard`, `self_play` |
| `games` | партии: результат, время, длительность, JSON-снимки позиции |
| `moves` | история ходов: `ply`, игрок, откуда/куда, снятая фишка, `move_text`, состояние |
| `models` | модели ИИ и их параметры |
| `experiments` | эксперименты с моделями |
| `experiment_results` | результаты партий в экспериментах |

Первичные и внешние ключи, `CHECK`, `UNIQUE`, индексы и каскадные удаления
описаны в `schema.sql`. ER-диаграмма: [`../docs/ER-база-данных.md`](../docs/ER-база-данных.md).

## Быстрый старт

```bash
python db.py init --game all
python db.py stats --game all
python db.py history --game morris --game-id 1
python db.py demo --game morris
python db.py demo --game checkers
```

`demo` играет случайную партию **настоящим движком** (мельница или шашки),
сохраняет все ходы в SQLite, затем загружает партию обратно и печатает историю.

## Сохранение и загрузка из Python

```python
import db, game_db

conn = db.connect("data/morris.db")
user_id = db.get_or_create_user(conn, "alice")
mode_id = db.get_game_mode(conn, "pvp")["id"]

recorder = game_db.MorrisRecorder(conn, user_id, mode_id, "bob")
recorder.apply(("put", 0, None))
recorder.apply(("put", 9, None))
# ... партия ...
recorder.finish(duration_seconds=120)

loaded = db.load_game(conn, recorder.game_id)
print(loaded["game"])
for move in loaded["moves"]:
    print(move["ply"], move["player"], move["move_text"])

conn.close()
```

Для шашек:

```python
recorder = game_db.CheckersRecorder(conn, user_id, mode_id, "bob")
recorder.apply((5, 0, 4, 1))
recorder.finish(duration_seconds=90)
```

`game_db.py` не меняет `checkers.py` и `engine/*` — он только импортирует их.

## Статистика

Представления:

- `v_user_stats` — победы, число партий, винрейт, средняя/суммарная длительность;
- `v_leaderboard` — рейтинг через `RANK()`;
- `v_game_mode_stats` — статистика по режимам;
- `v_model_stats` — статистика моделей;
- `v_experiment_summary` — сводка экспериментов;
- `v_game_history` — партии и число ходов;
- `v_move_history` — история ходов.

`python db.py stats --game all` выводит рейтинг, режимы, модели и эксперименты.
Примеры SQL с `JOIN`, `GROUP BY`, `HAVING`, агрегатами, сортировкой и
подзапросами лежат в [`queries.sql`](queries.sql).

## Ограничения

База — отдельный слой: существующий веб-интерфейс мельницы по-прежнему
сохраняет партии в IndexedDB браузера (`web/storage.js` не изменялся).
SQLite используется из Python-кода, CLI и тестов.

# База данных (SQLite)

База добавлена отдельным слоем поверх существующего кода. Файлы
`checkers.py`, `engine/*` и `web/*` не изменялись.

| Игра | Движок | База |
|---|---|---|
| Мельница | `engine/morris*.py` | `data/morris.db` |
| Шашки | `checkers.py` | `data/checkers.db` |

## Быстрый старт

```bash
python db.py init --game all
python db.py stats --game all
python db.py history --game morris --game-id 1
python db.py demo --game morris
python db.py demo --game checkers
```

`demo` играет случайную партию настоящим движком, сохраняет все ходы в SQLite,
загружает партию обратно и печатает историю.

## Документация

- [`database/README.md`](database/README.md) — таблицы, API, примеры.
- [`docs/ER-база-данных.md`](docs/ER-база-данных.md) — ER-диаграмма.
- [`database/queries.sql`](database/queries.sql) — SQL-статистика.

## Тесты

```bash
python -m unittest discover -s tests -v
```

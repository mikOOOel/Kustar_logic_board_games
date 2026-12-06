-- ============================================================
--  Kustar_logic_board_games / SQLite schema
--
--  Одна схема используется для двух баз:
--    data/morris.db    — мельница
--    data/checkers.db  — шашки
--
--  Таблицы:
--    users              — пользователи
--    game_modes         — режимы игры
--    games              — партии (сохранение/загрузка)
--    moves              — история ходов
--    models             — модели ИИ
--    experiments        — эксперименты
--    experiment_results — результаты партий в экспериментах
-- ============================================================

PRAGMA foreign_keys = ON;

-- ------------------------------------------------------------
-- Пользователи
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    username     TEXT    NOT NULL UNIQUE
                         CHECK (length(trim(username)) BETWEEN 2 AND 32),
    display_name TEXT,
    created_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    last_seen_at TEXT
);

-- ------------------------------------------------------------
-- Режимы игры
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS game_modes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    code        TEXT    NOT NULL UNIQUE CHECK (length(trim(code)) > 0),
    name        TEXT    NOT NULL UNIQUE CHECK (length(trim(name)) > 0),
    description TEXT,
    is_active   INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1))
);

-- ------------------------------------------------------------
-- Партии
-- initial_state / final_state — JSON-снимки позиции.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS games (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id          INTEGER NOT NULL REFERENCES users(id)      ON DELETE CASCADE,
    game_mode_id     INTEGER NOT NULL REFERENCES game_modes(id) ON DELETE RESTRICT,
    opponent_name    TEXT    NOT NULL DEFAULT 'AI',
    status           TEXT    NOT NULL DEFAULT 'in_progress'
                             CHECK (status IN ('in_progress', 'finished', 'abandoned')),
    result           TEXT    CHECK (result IS NULL OR result IN ('win', 'loss', 'draw')),
    started_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    finished_at      TEXT,
    duration_seconds INTEGER CHECK (duration_seconds IS NULL OR duration_seconds >= 0),
    initial_state    TEXT,
    final_state      TEXT,
    CHECK (finished_at IS NULL OR finished_at >= started_at),
    CHECK (result IS NULL OR status = 'finished'),
    CHECK (status <> 'finished' OR (
        result IS NOT NULL AND finished_at IS NOT NULL AND duration_seconds IS NOT NULL
    ))
);

-- ------------------------------------------------------------
-- История ходов
-- ply — номер полухода внутри партии (1, 2, 3, …).
-- move_text — ход в человекочитаемой нотации ("d6", "a1-d1xg7", "17-21").
-- board_state — JSON-снимок позиции после хода.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS moves (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id      INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    ply          INTEGER NOT NULL CHECK (ply >= 1),
    player       TEXT    NOT NULL CHECK (player IN ('X', 'O', 'white', 'black')),
    move_type    TEXT    NOT NULL DEFAULT 'move'
                         CHECK (move_type IN ('place', 'move', 'capture', 'promotion', 'special')),
    from_pos     INTEGER CHECK (from_pos IS NULL OR from_pos >= 0),
    to_pos       INTEGER CHECK (to_pos IS NULL OR to_pos >= 0),
    captured_pos INTEGER CHECK (captured_pos IS NULL OR captured_pos >= 0),
    move_text    TEXT,
    board_state  TEXT,
    created_at   TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (game_id, ply),
    CHECK (from_pos IS NOT NULL OR to_pos IS NOT NULL
           OR captured_pos IS NOT NULL OR move_text IS NOT NULL
           OR board_state IS NOT NULL)
);

-- ------------------------------------------------------------
-- Модели ИИ
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS models (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL CHECK (length(trim(name)) > 0),
    algorithm  TEXT    NOT NULL CHECK (length(trim(algorithm)) > 0),
    version    TEXT    NOT NULL DEFAULT '1.0',
    parameters TEXT,
    created_at TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (name, version)
);

-- ------------------------------------------------------------
-- Эксперименты
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS experiments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    model_id    INTEGER NOT NULL REFERENCES models(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL CHECK (length(trim(name)) > 0),
    status      TEXT    NOT NULL DEFAULT 'planned'
                        CHECK (status IN ('planned', 'running', 'finished', 'failed')),
    started_at  TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    finished_at TEXT,
    notes       TEXT,
    CHECK (finished_at IS NULL OR finished_at >= started_at)
);

-- ------------------------------------------------------------
-- Результаты эксперимента: одна строка = одна партия модели.
-- result указан с точки зрения модели: win/loss/draw.
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS experiment_results (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    experiment_id    INTEGER NOT NULL REFERENCES experiments(id) ON DELETE CASCADE,
    game_id          INTEGER NOT NULL REFERENCES games(id)       ON DELETE CASCADE,
    result           TEXT    NOT NULL CHECK (result IN ('win', 'loss', 'draw')),
    duration_seconds INTEGER NOT NULL CHECK (duration_seconds >= 0),
    score            INTEGER NOT NULL DEFAULT 0 CHECK (score >= 0),
    created_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (experiment_id, game_id)
);

-- ------------------------------------------------------------
-- Индексы
-- ------------------------------------------------------------
CREATE INDEX IF NOT EXISTS idx_games_user         ON games(user_id);
CREATE INDEX IF NOT EXISTS idx_games_mode         ON games(game_mode_id);
CREATE INDEX IF NOT EXISTS idx_games_status       ON games(status);
CREATE INDEX IF NOT EXISTS idx_games_finished     ON games(finished_at);
CREATE INDEX IF NOT EXISTS idx_moves_game         ON moves(game_id, ply);
CREATE INDEX IF NOT EXISTS idx_experiments_model  ON experiments(model_id);
CREATE INDEX IF NOT EXISTS idx_results_experiment ON experiment_results(experiment_id);
CREATE INDEX IF NOT EXISTS idx_results_game       ON experiment_results(game_id);
CREATE INDEX IF NOT EXISTS idx_results_result     ON experiment_results(result);

-- ------------------------------------------------------------
-- Представления для статистики
-- ------------------------------------------------------------

CREATE VIEW IF NOT EXISTS v_user_stats AS
SELECT
    u.id AS user_id,
    u.username,
    COUNT(g.id) AS games_total,
    COALESCE(SUM(CASE WHEN g.result = 'win'  THEN 1 ELSE 0 END), 0) AS wins,
    COALESCE(SUM(CASE WHEN g.result = 'loss' THEN 1 ELSE 0 END), 0) AS losses,
    COALESCE(SUM(CASE WHEN g.result = 'draw' THEN 1 ELSE 0 END), 0) AS draws,
    ROUND(
        100.0 * COALESCE(SUM(CASE WHEN g.result = 'win' THEN 1 ELSE 0 END), 0)
        / NULLIF(COUNT(g.result), 0), 2
    ) AS win_rate_pct,
    ROUND(AVG(g.duration_seconds), 2) AS avg_duration_seconds,
    COALESCE(SUM(g.duration_seconds), 0) AS total_duration_seconds,
    MAX(g.finished_at) AS last_played_at
FROM users u
LEFT JOIN games g
       ON g.user_id = u.id
      AND g.status = 'finished'
GROUP BY u.id, u.username;

CREATE VIEW IF NOT EXISTS v_leaderboard AS
SELECT
    user_id,
    username,
    games_total,
    wins,
    losses,
    draws,
    win_rate_pct,
    avg_duration_seconds,
    total_duration_seconds,
    last_played_at,
    RANK() OVER (
        ORDER BY wins DESC, win_rate_pct DESC, games_total DESC
    ) AS rating_place
FROM v_user_stats
WHERE games_total > 0;

CREATE VIEW IF NOT EXISTS v_game_mode_stats AS
SELECT
    gm.id AS game_mode_id,
    gm.code,
    gm.name,
    COUNT(g.id) AS games_total,
    COALESCE(SUM(CASE WHEN g.result = 'win'  THEN 1 ELSE 0 END), 0) AS wins,
    COALESCE(SUM(CASE WHEN g.result = 'loss' THEN 1 ELSE 0 END), 0) AS losses,
    COALESCE(SUM(CASE WHEN g.result = 'draw' THEN 1 ELSE 0 END), 0) AS draws,
    ROUND(AVG(g.duration_seconds), 2) AS avg_duration_seconds,
    COALESCE(SUM(g.duration_seconds), 0) AS total_duration_seconds
FROM game_modes gm
LEFT JOIN games g
       ON g.game_mode_id = gm.id
      AND g.status = 'finished'
GROUP BY gm.id, gm.code, gm.name;

CREATE VIEW IF NOT EXISTS v_model_stats AS
SELECT
    m.id AS model_id,
    m.name AS model_name,
    m.algorithm,
    m.version,
    COUNT(r.id) AS games_total,
    COALESCE(SUM(CASE WHEN r.result = 'win'  THEN 1 ELSE 0 END), 0) AS wins,
    COALESCE(SUM(CASE WHEN r.result = 'loss' THEN 1 ELSE 0 END), 0) AS losses,
    COALESCE(SUM(CASE WHEN r.result = 'draw' THEN 1 ELSE 0 END), 0) AS draws,
    ROUND(
        100.0 * COALESCE(SUM(CASE WHEN r.result = 'win' THEN 1 ELSE 0 END), 0)
        / NULLIF(COUNT(r.id), 0), 2
    ) AS win_rate_pct,
    ROUND(AVG(r.duration_seconds), 2) AS avg_duration_seconds,
    COALESCE(SUM(r.score), 0) AS total_score
FROM models m
LEFT JOIN experiments e       ON e.model_id = m.id
LEFT JOIN experiment_results r ON r.experiment_id = e.id
GROUP BY m.id, m.name, m.algorithm, m.version;

CREATE VIEW IF NOT EXISTS v_experiment_summary AS
SELECT
    e.id AS experiment_id,
    e.name AS experiment_name,
    e.status,
    m.name AS model_name,
    m.algorithm,
    m.version,
    COUNT(r.id) AS games_total,
    COALESCE(SUM(CASE WHEN r.result = 'win'  THEN 1 ELSE 0 END), 0) AS wins,
    COALESCE(SUM(CASE WHEN r.result = 'loss' THEN 1 ELSE 0 END), 0) AS losses,
    COALESCE(SUM(CASE WHEN r.result = 'draw' THEN 1 ELSE 0 END), 0) AS draws,
    ROUND(AVG(r.duration_seconds), 2) AS avg_duration_seconds,
    COALESCE(SUM(r.score), 0) AS total_score
FROM experiments e
JOIN models m ON m.id = e.model_id
LEFT JOIN experiment_results r ON r.experiment_id = e.id
GROUP BY e.id, e.name, e.status, m.name, m.algorithm, m.version;

CREATE VIEW IF NOT EXISTS v_game_history AS
SELECT
    g.id AS game_id,
    u.username,
    gm.code AS mode_code,
    gm.name AS mode_name,
    g.opponent_name,
    g.status,
    g.result,
    g.started_at,
    g.finished_at,
    g.duration_seconds,
    COUNT(m.id) AS moves_count
FROM games g
JOIN users u      ON u.id = g.user_id
JOIN game_modes gm ON gm.id = g.game_mode_id
LEFT JOIN moves m  ON m.game_id = g.id
GROUP BY g.id, u.username, gm.code, gm.name, g.opponent_name,
         g.status, g.result, g.started_at, g.finished_at, g.duration_seconds;

CREATE VIEW IF NOT EXISTS v_move_history AS
SELECT
    m.game_id,
    u.username,
    m.ply,
    m.player,
    m.move_type,
    m.from_pos,
    m.to_pos,
    m.captured_pos,
    m.move_text,
    m.board_state,
    m.created_at
FROM moves m
JOIN games g ON g.id = m.game_id
JOIN users u ON u.id = g.user_id
ORDER BY m.game_id, m.ply;

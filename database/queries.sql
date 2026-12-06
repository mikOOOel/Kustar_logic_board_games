-- ============================================================
--  Примеры SQL-запросов (SQLite)
--  Запуск: sqlite3 data/morris.db < database/queries.sql
--  или:    sqlite3 data/checkers.db < database/queries.sql
-- ============================================================

-- 1. Победы, число партий и длительность по пользователям.
SELECT
    username,
    games_total,
    wins,
    losses,
    draws,
    win_rate_pct,
    avg_duration_seconds,
    total_duration_seconds
FROM v_user_stats
ORDER BY wins DESC, win_rate_pct DESC;

-- 2. Рейтинг игроков (оконная функция RANK).
SELECT
    rating_place,
    username,
    wins,
    games_total,
    win_rate_pct,
    avg_duration_seconds
FROM v_leaderboard
ORDER BY rating_place;

-- 3. Статистика по игровым режимам.
SELECT
    code,
    name,
    games_total,
    wins,
    losses,
    draws,
    avg_duration_seconds
FROM v_game_mode_stats
ORDER BY games_total DESC;

-- 4. Статистика моделей ИИ по результатам экспериментов.
SELECT
    model_name,
    algorithm,
    version,
    games_total,
    wins,
    losses,
    draws,
    win_rate_pct,
    avg_duration_seconds,
    total_score
FROM v_model_stats
ORDER BY win_rate_pct DESC, games_total DESC;

-- 5. Сводка экспериментов.
SELECT
    experiment_id,
    experiment_name,
    status,
    model_name,
    games_total,
    wins,
    losses,
    draws,
    avg_duration_seconds,
    total_score
FROM v_experiment_summary
ORDER BY experiment_id;

-- 6. Загрузка одной партии: карточка партии.
SELECT
    g.id              AS game_id,
    u.username,
    gm.name           AS game_mode,
    g.opponent_name,
    g.status,
    g.result,
    g.started_at,
    g.finished_at,
    g.duration_seconds,
    g.initial_state,
    g.final_state
FROM games g
JOIN users u       ON u.id = g.user_id
JOIN game_modes gm ON gm.id = g.game_mode_id
WHERE g.id = 1;

-- 7. История ходов партии (ORDER BY по номеру полухода).
SELECT
    ply,
    player,
    move_type,
    from_pos,
    to_pos,
    captured_pos,
    move_text,
    board_state,
    created_at
FROM v_move_history
WHERE game_id = 1
ORDER BY ply;

-- 8. Список партий с числом ходов (JOIN + COUNT + GROUP BY).
SELECT
    game_id,
    username,
    mode_code,
    opponent_name,
    status,
    result,
    duration_seconds,
    moves_count
FROM v_game_history
ORDER BY started_at DESC;

-- 9. Победы каждого пользователя (JOIN + WHERE + COUNT + HAVING).
SELECT
    u.username,
    COUNT(*) AS wins
FROM users u
JOIN games g ON g.user_id = u.id
WHERE g.status = 'finished'
  AND g.result = 'win'
GROUP BY u.id, u.username
HAVING COUNT(*) >= 1
ORDER BY wins DESC, u.username;

-- 10. Средняя длительность партий по режиму и результату.
SELECT
    gm.name AS game_mode,
    g.result,
    COUNT(*) AS games_total,
    ROUND(AVG(g.duration_seconds), 2) AS avg_duration_seconds
FROM games g
JOIN game_modes gm ON gm.id = g.game_mode_id
WHERE g.status = 'finished'
GROUP BY gm.id, gm.name, g.result
ORDER BY gm.name, g.result;

-- 11. Количество партий и ходов по пользователям.
SELECT
    u.username,
    COUNT(DISTINCT g.id) AS games_total,
    COUNT(m.id)          AS moves_total,
    ROUND(AVG(g.duration_seconds), 2) AS avg_duration_seconds
FROM users u
JOIN games g ON g.user_id = u.id
LEFT JOIN moves m ON m.game_id = g.id
WHERE g.status = 'finished'
GROUP BY u.id, u.username
ORDER BY moves_total DESC;

-- 12. Лучшая модель по каждому алгоритму (подзапрос + MAX).
SELECT
    v.algorithm,
    v.model_name,
    v.win_rate_pct,
    v.games_total
FROM v_model_stats v
WHERE v.win_rate_pct = (
    SELECT MAX(v2.win_rate_pct)
    FROM v_model_stats v2
    WHERE v2.algorithm = v.algorithm
)
ORDER BY v.algorithm;

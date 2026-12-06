-- ============================================================
--  Демонстрационные данные для базы «Мельница» (data/morris.db)
-- ============================================================

PRAGMA foreign_keys = ON;

INSERT INTO users (id, username, display_name, created_at, last_seen_at) VALUES
    (1, 'alice', 'Алиса', '2026-11-01T09:00:00Z', '2026-12-05T18:20:00Z'),
    (2, 'bob',   'Боб',   '2026-11-02T10:15:00Z', '2026-12-02T12:15:00Z'),
    (3, 'carol', 'Кэрол', '2026-11-03T11:30:00Z', '2026-12-05T18:00:00Z');

INSERT INTO game_modes (id, code, name, description) VALUES
    (1, 'pvp',          'Вдвоём',              'Два игрока за одним устройством'),
    (2, 'human_white',  'Человек белыми',      'Человек играет белыми против компьютера'),
    (3, 'human_black',  'Человек чёрными',     'Человек играет чёрными против компьютера'),
    (4, 'ai_easy',      'ИИ: лёгкий',          'Глубина поиска 2'),
    (5, 'ai_hard',      'ИИ: сложный',         'Глубина поиска 6'),
    (6, 'self_play',    'Самоигра',            'Автоматическая партия движка');

INSERT INTO games
    (id, user_id, game_mode_id, opponent_name, status, result,
     started_at, finished_at, duration_seconds, initial_state, final_state)
VALUES
    (1, 1, 4, 'AI Easy', 'finished', 'win',
     '2026-12-01T10:00:00Z', '2026-12-01T10:04:05Z', 245,
     '{"board":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],"turn":1,"hand":[9,9],"moves_count":0}',
     '{"board":[0,1,1,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,0,-1,0,0],"turn":-1,"hand":[0,0],"moves_count":0}'),

    (2, 1, 5, 'AI Hard', 'finished', 'loss',
     '2026-12-01T11:00:00Z', '2026-12-01T11:06:50Z', 410,
     '{"board":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],"turn":1,"hand":[9,9],"moves_count":0}',
     '{"board":[1,1,0,0,-1,-1,-1,-1,-1,-1,0,0,0,0,0,0,0,0,0,0,0,0,0,0],"turn":1,"hand":[0,0],"moves_count":0}'),

    (3, 2, 4, 'AI Easy', 'finished', 'win',
     '2026-12-02T09:30:00Z', '2026-12-02T09:33:00Z', 180,
     '{"board":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],"turn":1,"hand":[9,9],"moves_count":0}',
     '{"board":[1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,-1,-1,0,0],"turn":-1,"hand":[0,0],"moves_count":0}'),

    (4, 2, 1, 'carol', 'finished', 'draw',
     '2026-12-02T12:00:00Z', '2026-12-02T12:10:20Z', 620,
     '{"board":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],"turn":1,"hand":[9,9],"moves_count":0}',
     '{"board":[1,1,1,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,-1,-1,-1,-1],"turn":1,"hand":[0,0],"moves_count":100}'),

    (5, 3, 5, 'AI Hard', 'finished', 'loss',
     '2026-12-03T14:00:00Z', '2026-12-03T14:05:00Z', 300,
     '{"board":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],"turn":1,"hand":[9,9],"moves_count":0}',
     '{"board":[1,1,1,1,1,1,0,0,-1,-1,0,0,0,0,0,0,0,0,0,0,0,0,0,0],"turn":1,"hand":[0,0],"moves_count":0}'),

    (6, 3, 4, 'AI Easy', 'in_progress', NULL,
     '2026-12-05T18:00:00Z', NULL, NULL,
     '{"board":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],"turn":1,"hand":[9,9],"moves_count":0}', NULL),

    (7, 1, 4, 'Random Bot', 'finished', 'win',
     '2026-12-04T16:00:00Z', '2026-12-04T16:03:40Z', 220,
     '{"board":[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0],"turn":1,"hand":[9,9],"moves_count":0}',
     '{"board":[1,1,1,0,0,0,0,0,0,1,0,0,0,0,0,0,0,0,0,0,-1,0,0,0],"turn":-1,"hand":[0,0],"moves_count":0}');

INSERT INTO moves
    (game_id, ply, player, move_type, from_pos, to_pos, captured_pos, move_text, board_state, created_at)
VALUES
    (1, 1, 'white', 'place',   NULL, 0,  NULL, 'a7',
     '{"phase":"placing","chips":{"white":[0],"black":[]}}', '2026-12-01T10:00:10Z'),
    (1, 2, 'black', 'place',   NULL, 9,  NULL, 'd6',
     '{"phase":"placing","chips":{"white":[0],"black":[9]}}', '2026-12-01T10:00:25Z'),
    (1, 3, 'white', 'place',   NULL, 1,  NULL, 'd7',
     '{"phase":"placing","chips":{"white":[0,1],"black":[9]}}', '2026-12-01T10:00:40Z'),
    (1, 4, 'black', 'place',   NULL, 10, NULL, 'f6',
     '{"phase":"placing","chips":{"white":[0,1],"black":[9,10]}}', '2026-12-01T10:01:00Z'),
    (1, 5, 'white', 'place',   NULL, 2,  NULL, 'g7',
     '{"phase":"placing","chips":{"white":[0,1,2],"black":[9,10]},"mill":[0,1,2]}', '2026-12-01T10:01:20Z'),
    (1, 6, 'white', 'capture', NULL, NULL, 9, 'g7xd6',
     '{"phase":"placing","chips":{"white":[0,1,2],"black":[10]}}', '2026-12-01T10:01:35Z'),
    (1, 7, 'black', 'place',   NULL, 21, NULL, 'd3',
     '{"phase":"placing","chips":{"white":[0,1,2],"black":[10,21]}}', '2026-12-01T10:02:00Z'),
    (1, 8, 'white', 'move',    0,    9,  NULL, 'a7-d6',
     '{"phase":"moving","chips":{"white":[1,2,9],"black":[10,21]}}', '2026-12-01T10:02:20Z');

INSERT INTO models (id, name, algorithm, version, parameters, created_at) VALUES
    (1, 'Morris Minimax d3',    'minimax',    '1.0', '{"depth":3}',         '2026-11-20T12:00:00Z'),
    (2, 'Morris Alpha-Beta d6', 'alpha-beta', '1.1', '{"depth":6}',         '2026-11-21T12:00:00Z'),
    (3, 'Morris Random',        'random',     '1.0', '{"probability":0.5}', '2026-11-22T12:00:00Z');

INSERT INTO experiments (id, model_id, name, status, started_at, finished_at, notes) VALUES
    (1, 1, 'Minimax d3 против лёгкого режима', 'finished',
     '2026-12-01T10:00:00Z', '2026-12-02T09:33:00Z', 'Базовая линия'),
    (2, 2, 'Alpha-Beta d6 против сложного режима', 'finished',
     '2026-12-01T11:00:00Z', '2026-12-03T14:05:00Z', 'Проверка силы поиска'),
    (3, 3, 'Random baseline', 'finished',
     '2026-12-04T16:00:00Z', '2026-12-04T16:03:40Z', 'Случайный соперник');

INSERT INTO experiment_results
    (experiment_id, game_id, result, duration_seconds, score, created_at)
VALUES
    (1, 1, 'loss', 245, 0,   '2026-12-01T10:04:05Z'),
    (1, 3, 'loss', 180, 0,   '2026-12-02T09:33:00Z'),
    (2, 2, 'win',  410, 100, '2026-12-01T11:06:50Z'),
    (2, 5, 'win',  300, 100, '2026-12-03T14:05:00Z'),
    (3, 7, 'loss', 220, 0,   '2026-12-04T16:03:40Z');

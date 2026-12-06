-- ============================================================
--  Демонстрационные данные для базы «Шашки» (data/checkers.db)
-- ============================================================

PRAGMA foreign_keys = ON;

INSERT INTO users (id, username, display_name, created_at, last_seen_at) VALUES
    (1, 'alice', 'Алиса', '2026-11-01T09:00:00Z', '2026-12-05T19:10:00Z'),
    (2, 'bob',   'Боб',   '2026-11-02T10:15:00Z', '2026-12-04T17:40:00Z'),
    (3, 'carol', 'Кэрол', '2026-11-03T11:30:00Z', '2026-12-05T18:00:00Z');

INSERT INTO game_modes (id, code, name, description) VALUES
    (1, 'pvp',          'Вдвоём',              'Два игрока за одним устройством'),
    (2, 'human_white',  'Человек белыми',      'Человек играет белыми против компьютера'),
    (3, 'human_black',  'Человек чёрными',     'Человек играет чёрными против компьютера'),
    (4, 'ai_easy',      'ИИ: лёгкий',          'Глубина поиска 2'),
    (5, 'ai_hard',      'ИИ: сложный',         'MCTS, 1000 rollouts'),
    (6, 'self_play',    'Самоигра',            'Автоматическая партия движка');

INSERT INTO games
    (id, user_id, game_mode_id, opponent_name, status, result,
     started_at, finished_at, duration_seconds, initial_state, final_state)
VALUES
    (1, 1, 4, 'AI Easy', 'finished', 'win',
     '2026-12-01T09:00:00Z', '2026-12-01T09:03:20Z', 200,
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":1}',
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":-1,"white_pieces":4,"black_pieces":1}'),

    (2, 1, 5, 'AI Hard', 'finished', 'loss',
     '2026-12-01T10:00:00Z', '2026-12-01T10:07:30Z', 450,
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":1}',
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":1,"white_pieces":2,"black_pieces":5}'),

    (3, 2, 4, 'AI Easy', 'finished', 'win',
     '2026-12-02T11:00:00Z', '2026-12-02T11:04:10Z', 250,
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":1}',
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":-1,"white_pieces":5,"black_pieces":2}'),

    (4, 2, 1, 'carol', 'finished', 'draw',
     '2026-12-03T13:00:00Z', '2026-12-03T13:12:00Z', 720,
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":1}',
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":1,"white_pieces":1,"black_pieces":1}'),

    (5, 3, 5, 'AI Hard', 'finished', 'loss',
     '2026-12-04T15:00:00Z', '2026-12-04T15:05:00Z', 300,
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":1}',
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":1,"white_pieces":1,"black_pieces":6}'),

    (6, 3, 4, 'AI Easy', 'in_progress', NULL,
     '2026-12-05T18:00:00Z', NULL, NULL,
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":1}', NULL),

    (7, 1, 4, 'Random Bot', 'finished', 'win',
     '2026-12-04T17:00:00Z', '2026-12-04T17:04:00Z', 240,
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":1}',
     '{"board":[[0,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0]],"turn":-1,"white_pieces":3,"black_pieces":0}');

INSERT INTO moves
    (game_id, ply, player, move_type, from_pos, to_pos, captured_pos, move_text, board_state, created_at)
VALUES
    (1, 1, 'white', 'move',    17, 21, NULL, 'b6-c5',
     '{"ply":1,"from":[2,1],"to":[2,5]}', '2026-12-01T09:00:10Z'),
    (1, 2, 'black', 'move',    42, 38, NULL, 'f3-e4',
     '{"ply":2,"from":[5,2],"to":[5,6]}', '2026-12-01T09:00:25Z'),
    (1, 3, 'white', 'move',    21, 26, NULL, 'c5-d4',
     '{"ply":3,"from":[2,5],"to":[3,2]}', '2026-12-01T09:00:45Z'),
    (1, 4, 'black', 'move',    38, 33, NULL, 'e4-d5',
     '{"ply":4,"from":[5,6],"to":[4,1]}', '2026-12-01T09:01:05Z'),
    (1, 5, 'white', 'move',    26, 31, NULL, 'd4-e3',
     '{"ply":5,"from":[3,2],"to":[3,7]}', '2026-12-01T09:01:30Z'),
    (1, 6, 'black', 'move',    33, 28, NULL, 'd5-c6',
     '{"ply":6,"from":[4,1],"to":[3,4]}', '2026-12-01T09:01:50Z'),
    (1, 7, 'white', 'capture', 31, 40, 35,   'e3xg5',
     '{"ply":7,"from":[3,7],"to":[5,0],"captured":[4,3]}', '2026-12-01T09:02:15Z');

INSERT INTO models (id, name, algorithm, version, parameters, created_at) VALUES
    (1, 'Checkers Minimax d4', 'minimax', '1.0', '{"depth":4}',         '2026-11-20T12:00:00Z'),
    (2, 'Checkers MCTS 1000',  'mcts',    '1.0', '{"rollouts":1000}',   '2026-11-21T12:00:00Z'),
    (3, 'Checkers Random',     'random',  '1.0', '{"probability":0.5}', '2026-11-22T12:00:00Z');

INSERT INTO experiments (id, model_id, name, status, started_at, finished_at, notes) VALUES
    (1, 1, 'Minimax d4 против лёгкого режима', 'finished',
     '2026-12-01T09:00:00Z', '2026-12-02T11:04:10Z', 'Базовая линия'),
    (2, 2, 'MCTS 1000 против сложного режима', 'finished',
     '2026-12-01T10:00:00Z', '2026-12-04T15:05:00Z', 'Проверка rollouts'),
    (3, 3, 'Random baseline', 'finished',
     '2026-12-04T17:00:00Z', '2026-12-04T17:04:00Z', 'Случайный соперник');

INSERT INTO experiment_results
    (experiment_id, game_id, result, duration_seconds, score, created_at)
VALUES
    (1, 1, 'loss', 200, 0,   '2026-12-01T09:03:20Z'),
    (1, 3, 'loss', 250, 0,   '2026-12-02T11:04:10Z'),
    (2, 2, 'win',  450, 100, '2026-12-01T10:07:30Z'),
    (2, 5, 'win',  300, 100, '2026-12-04T15:05:00Z'),
    (3, 7, 'loss', 240, 0,   '2026-12-04T17:04:00Z');

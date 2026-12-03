
START_PIECES = 9      # сколько фишек у каждого игрока в начале
FLYING = True         # "полёт": когда осталось ровно 3 фишки, можно ходить в любую пустую точку
DRAW_LIMIT = 100      # ничья, если столько ходов подряд (каждого игрока) без снятия фишки

WHITE = 1
BLACK = -1
EMPTY = 0

# Названия точек как на шахматной сетке 7x7: столбцы a-g, строки 1-7.
# Нужны для записи ходов ("a1-d1") и подписей на доске.
POINT_NAMES = [
    "a7", "d7", "g7", "g4", "g1", "d1", "a1", "a4",   # внешний квадрат 0..7
    "b6", "d6", "f6", "f4", "f2", "d2", "b2", "b4",   # средний квадрат 8..15
    "c5", "d5", "e5", "e4", "e3", "d3", "c3", "c4",   # внутренний квадрат 16..23
]



# Устройство доски: мельницы (тройки точек) и соседи каждой точки


def _build_mills():
    mills = []
    # 12 мельниц на сторонах квадратов (по 4 в каждом из трёх квадратов)
    for ring in range(3):
        base = ring * 8
        for start in (0, 2, 4, 6):
            mills.append((base + start, base + start + 1, base + (start + 2) % 8))
    # 4 мельницы, которые пересекают все три квадрата через середины сторон
    for p in (1, 3, 5, 7):
        mills.append((p, p + 8, p + 16))
    return mills


def _build_neighbors():
    
    neighbors = [[] for _ in range(24)]
    # соседи внутри одного квадрата: точка и следующая за ней по кругу
    for ring in range(3):
        base = ring * 8
        for p in range(8):
            a = base + p
            b = base + (p + 1) % 8
            neighbors[a].append(b)
            neighbors[b].append(a)
    # связи между квадратами идут только через середины сторон (1, 3, 5, 7)
    for p in (1, 3, 5, 7):
        for ring in range(2):
            a = ring * 8 + p
            b = (ring + 1) * 8 + p
            neighbors[a].append(b)
            neighbors[b].append(a)
    return neighbors


def _build_mills_at(mills):
    
    mills_at = [[] for _ in range(24)]
    for mill in mills:
        for p in mill:
            mills_at[p].append(mill)
    return mills_at


MILLS = _build_mills()
NEIGHBORS = _build_neighbors()
MILLS_AT = _build_mills_at(MILLS)




def hand_index(player):
   
    if player == WHITE:
        return 0
    return 1


def count_on_board(board, player):
    
    count = 0
    for value in board:
        if value == player:
            count += 1
    return count


def forms_mill(board, point, player):
    
    for mill in MILLS_AT[point]:
        if board[mill[0]] == player and board[mill[1]] == player and board[mill[2]] == player:
            return True
    return False


def removable_points(board, victim):
    free = []        # фишки вне мельниц
    everything = []  # все фишки соперника
    for p in range(24):
        if board[p] == victim:
            everything.append(p)
            if not forms_mill(board, p, victim):
                free.append(p)
    if free:
        return free
    return everything


def can_fly(state, player):
    if not FLYING:
        return False
    if state["hand"][hand_index(player)] != 0:
        return False
    return count_on_board(state["board"], player) == 3



# Основной интерфейс


def new_game():

    return {
        "board": [EMPTY] * 24,
        "turn": WHITE,
        "hand": [START_PIECES, START_PIECES],
        "moves_count": 0,
    }


def turn(state):
    return state["turn"]


def legal_moves(state):
    
    board = state["board"]
    player = state["turn"]
    opponent = -player
    work = board[:]        # рабочая копия: на ней пробуем ходы, исходная позиция не меняется
    moves = []

    if state["hand"][hand_index(player)] > 0:
        # Фаза расстановки: можно поставить фишку в любую пустую точку
        for to in range(24):
            if board[to] != EMPTY:
                continue
            work[to] = player
            if forms_mill(work, to, player):
                for r in removable_points(work, opponent):
                    moves.append(("put", to, r))
            else:
                moves.append(("put", to, None))
            work[to] = EMPTY
    else:
        # Фаза перемещения: шаг на соседнюю пустую точку (или полёт на любую)
        flying = can_fly(state, player)
        for frm in range(24):
            if board[frm] != player:
                continue
            if flying:
                targets = range(24)
            else:
                targets = NEIGHBORS[frm]
            for to in targets:
                if board[to] != EMPTY:
                    continue
                work[frm] = EMPTY
                work[to] = player
                if forms_mill(work, to, player):
                    for r in removable_points(work, opponent):
                        moves.append(("move", frm, to, r))
                else:
                    moves.append(("move", frm, to, None))
                work[frm] = player
                work[to] = EMPTY
    return moves


def apply_move(state, move):
    player = state["turn"]
    board = state["board"][:]
    hand = state["hand"][:]

    if move[0] == "put":
        to = move[1]
        remove = move[2]
        board[to] = player
        hand[hand_index(player)] -= 1
    else:
        frm = move[1]
        to = move[2]
        remove = move[3]
        board[frm] = EMPTY
        board[to] = player

    if remove is not None:
        board[remove] = EMPTY

    # Счётчик ходов без снятия: сбрасывается при снятии и при расстановке
    if remove is not None or move[0] == "put":
        moves_count = 0
    else:
        moves_count = state["moves_count"] + 1

    return {
        "board": board,
        "turn": -player,
        "hand": hand,
        "moves_count": moves_count,
    }


def is_legal(state, move):
    return tuple(move) in legal_moves(state)


def has_any_move(state, player):
    board = state["board"]
    if state["hand"][hand_index(player)] > 0 or can_fly(state, player):
        return EMPTY in board
    for frm in range(24):
        if board[frm] == player:
            for to in NEIGHBORS[frm]:
                if board[to] == EMPTY:
                    return True
    return False


def winner(state):
    player = state["turn"]
    total = count_on_board(state["board"], player) + state["hand"][hand_index(player)]
    if total < 3:
        return -player
    if not has_any_move(state, player):
        return -player
    if state["moves_count"] >= DRAW_LIMIT:
        return 0
    return None


def is_over(state):
    """Закончена ли партия."""
    return winner(state) is not None


# Запись ходов и вывод позиции

def move_to_text(move):

    if move[0] == "put":
        text = POINT_NAMES[move[1]]
        remove = move[2]
    else:
        text = POINT_NAMES[move[1]] + "-" + POINT_NAMES[move[2]]
        remove = move[3]
    if remove is not None:
        text += "x" + POINT_NAMES[remove]
    return text


def show(state):
  
    symbols = {WHITE: "W", BLACK: "B", EMPTY: "."}
    b = [symbols[v] for v in state["board"]]
    rows = [
        "7  {0}-----------{1}-----------{2}",
        "   |           |           |",
        "6  |   {8}-------{9}-------{10}   |",
        "   |   |       |       |   |",
        "5  |   |   {16}---{17}---{18}   |   |",
        "   |   |   |       |   |   |",
        "4  {7}---{15}---{23}       {19}---{11}---{3}",
        "   |   |   |       |   |   |",
        "3  |   |   {22}---{21}---{20}   |   |",
        "   |   |       |       |   |",
        "2  |   {14}-------{13}-------{12}   |",
        "   |           |           |",
        "1  {6}-----------{5}-----------{4}",
        "   a   b   c   d   e   f   g",
    ]
    for row in rows:
        print(row.format(*b))
    if state["turn"] == WHITE:
        who = "белых"
    else:
        who = "чёрных"
    print("Ход", who, "| в руке: белые", state["hand"][0], ", чёрные", state["hand"][1],
          "| ходов без снятия:", state["moves_count"])


if __name__ == "__main__":
    # Небольшая демонстрация: запустите  python engine\morris.py
    game = new_game()
    show(game)
    print("Допустимых ходов:", len(legal_moves(game)))
    game = apply_move(game, ("put", 0, None))
    game = apply_move(game, ("put", 12, None))
    show(game)

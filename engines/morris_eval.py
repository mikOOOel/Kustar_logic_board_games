"""
Оценка позиции в мельнице.

Оценка - это одно число. Всегда считается С ТОЧКИ ЗРЕНИЯ БЕЛЫХ:
    больше нуля  - позиция лучше для белых,
    меньше нуля  - позиция лучше для чёрных,
    ноль         - примерно поровну.

Слагаемые оценки (для каждого игрока, потом из белых вычитаем чёрных):
    - сколько у него всего фишек (на доске + в руке): главное слагаемое;
    - сколько у него собранных мельниц;
    - сколько "почти мельниц": две его фишки на линии и третья точка свободна
      (это угроза собрать мельницу);
    - сколько его фишек заблокировано (штраф: у них нет свободных соседних точек).

Веса ниже можно спокойно менять и смотреть, как меняется игра.
"""

import math

from engines import morris

WIN_SCORE = 1000     # оценка выигранной партии (чем быстрее победа, тем чуть больше)
BAR_SCALE = 30       # насколько "круто" оценка превращается в шкалу от -1 до 1

W_PIECES = 10        # одна фишка
W_MILL = 5           # собранная мельница
W_TWO = 3            # два в ряд при свободной третьей точке
W_BLOCKED = 2        # штраф за заблокированную фишку


def count_mills(board, player):
    """Сколько мельниц собрано у игрока."""
    count = 0
    for mill in morris.MILLS:
        if board[mill[0]] == player and board[mill[1]] == player and board[mill[2]] == player:
            count += 1
    return count


def count_two_open(board, player):
    """Сколько линий, где у игрока две фишки, а третья точка пуста."""
    count = 0
    for mill in morris.MILLS:
        mine = 0
        empty = 0
        for p in mill:
            if board[p] == player:
                mine += 1
            elif board[p] == morris.EMPTY:
                empty += 1
        if mine == 2 and empty == 1:
            count += 1
    return count


def count_blocked(board, player):
    """Сколько фишек игрока не могут сделать шаг (все соседние точки заняты)."""
    count = 0
    for p in range(24):
        if board[p] != player:
            continue
        free = False
        for q in morris.NEIGHBORS[p]:
            if board[q] == morris.EMPTY:
                free = True
                break
        if not free:
            count += 1
    return count


def side_score(state, player):
    """Оценка позиции для одного игрока (чем больше, тем лучше ему)."""
    board = state["board"]
    on_board = morris.count_on_board(board, player)
    total = on_board + state["hand"][morris.hand_index(player)]

    score = W_PIECES * total
    score += W_MILL * count_mills(board, player)
    score += W_TWO * count_two_open(board, player)

    # Если осталось 3 фишки и можно летать, блокировка не страшна
    if not morris.can_fly(state, player):
        score -= W_BLOCKED * count_blocked(board, player)
    return score


def static_eval(state):
    """Оценка позиции без учёта конца партии (белые минус чёрные)."""
    return side_score(state, morris.WHITE) - side_score(state, morris.BLACK)


def terminal_score(winner, depth):
    """
    Оценка закончившейся партии. winner: 1, -1 или 0 (ничья).
    depth - сколько ходов поиска ещё оставалось: чем больше, тем быстрее случилась победа,
    поэтому быстрая победа оценивается выше медленной.
    """
    if winner == 0:
        return 0
    return winner * (WIN_SCORE + depth)


def evaluate(state, depth=0):
    """Полная оценка: учитывает и конец партии."""
    w = morris.winner(state)
    if w is not None:
        return terminal_score(w, depth)
    return static_eval(state)


def to_bar(score):
    """Превращает оценку в число от -1 до 1 для шкалы на странице."""
    if score >= WIN_SCORE:
        return 1.0
    if score <= -WIN_SCORE:
        return -1.0
    return math.tanh(score / BAR_SCALE)

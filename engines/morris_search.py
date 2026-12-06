"""
Поиск лучшего хода в мельнице: minimax с альфа-бета отсечением.

Идея: перебираем ходы на несколько шагов вперёд (глубина), в конце оцениваем позицию
функцией из morris_eval. Белые стараются сделать оценку как можно больше, чёрные как
можно меньше. Альфа-бета не считает ветки, которые заведомо не лучше уже найденных.
"""

import random

from engines import morris
from engines import morris_eval

INF = 10 ** 9


def ordered_moves(state):
    """Допустимые ходы, сначала те, где снимается фишка (так отсечение работает лучше)."""
    moves = morris.legal_moves(state)
    moves.sort(key=lambda mv: 0 if mv[-1] is not None else 1)
    return moves


def alphabeta(state, depth, alpha, beta):
    """
    Оценка позиции после перебора на depth ходов вперёд (с точки зрения белых).
    alpha - лучшее, что белые уже гарантировали себе, beta - лучшее для чёрных.
    """
    w = morris.winner(state)
    if w is not None:
        return morris_eval.terminal_score(w, depth)
    if depth == 0:
        return morris_eval.static_eval(state)

    if morris.turn(state) == morris.WHITE:
        best = -INF                       # белые ищут максимум
        for move in ordered_moves(state):
            value = alphabeta(morris.apply_move(state, move), depth - 1, alpha, beta)
            if value > best:
                best = value
            if best > alpha:
                alpha = best
            if alpha >= beta:             # чёрные сюда не пустят, остальное можно не считать
                break
        return best
    else:
        best = INF                        # чёрные ищут минимум
        for move in ordered_moves(state):
            value = alphabeta(morris.apply_move(state, move), depth - 1, alpha, beta)
            if value < best:
                best = value
            if best < beta:
                beta = best
            if alpha >= beta:
                break
        return best


def search_score(state, depth):
    """Оценка текущей позиции с учётом перебора на depth ходов (для шкалы на странице)."""
    return alphabeta(state, max(depth, 0), -INF, INF)


def best_move(state, depth):
    """
    Лучший ход для игрока, чей сейчас ход. Если несколько ходов одинаково хороши,
    выбирается случайный (чтобы партии не были одинаковыми).
    """
    depth = max(depth, 1)
    moves = ordered_moves(state)
    if not moves:
        raise ValueError("Нет допустимых ходов")
    white = (morris.turn(state) == morris.WHITE)

    best_value = None
    best_moves = []
    for move in moves:
        child = morris.apply_move(state, move)
        # Окно поиска сужаем по найденному лучшему значению: ходы, которые заведомо
        # хуже, отсекаются быстро, а равные лучшему считаются точно (оценки целые).
        if best_value is None:
            value = alphabeta(child, depth - 1, -INF, INF)
        elif white:
            value = alphabeta(child, depth - 1, best_value - 1, INF)
        else:
            value = alphabeta(child, depth - 1, -INF, best_value + 1)

        if best_value is None or (white and value > best_value) or (not white and value < best_value):
            best_value = value
            best_moves = [move]
        elif value == best_value:
            best_moves.append(move)
    return random.choice(best_moves)

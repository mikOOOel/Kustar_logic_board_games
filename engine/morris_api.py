"""
Мост между Python-движком и веб-страницей.

Страница (через worker.js) вызывает функции отсюда, а каждая функция возвращает
строку JSON. Здесь же хранится сама партия: список позиций, по которому работают
кнопки "назад" и "вперёд". Правила проверяет только Python, страница лишь показывает.
"""

import json

import morris
import morris_eval
import morris_search

history = [morris.new_game()]   # позиции партии: history[0] - начальная
done = []                       # сделанные ходы: done[i] привёл из history[i] в history[i + 1]
texts = []                      # те же ходы в виде текста ("a1-d1xg7")
pos = 0                         # номер текущей позиции в history

NOMINATIVE = {1: "белые", -1: "чёрные"}
GENITIVE = {1: "белых", -1: "чёрных"}


def _position_key(state):
    """Позиция как неизменяемое значение (чтобы считать повторения)."""
    return (tuple(state["board"]), state["turn"], tuple(state["hand"]))


def _repetitions():
    """Сколько раз текущая позиция (с тем же ходящим) встретилась в партии."""
    key = _position_key(history[pos])
    count = 0
    for i in range(pos + 1):
        if _position_key(history[i]) == key:
            count += 1
    return count


def _status():
    """Возвращает (закончена ли партия, победитель 1/-1/0 или None, текст результата)."""
    state = history[pos]
    w = morris.winner(state)
    if w is None:
        if _repetitions() >= 3:
            return True, 0, "Ничья: позиция повторилась три раза."
        return False, None, ""
    if w == 0:
        return True, 0, "Ничья: %d ходов подряд без снятия фишки." % morris.DRAW_LIMIT

    loser = -w
    total = (morris.count_on_board(state["board"], loser)
             + state["hand"][morris.hand_index(loser)])
    if total < 3:
        why = "у %s осталось меньше трёх фишек" % GENITIVE[loser]
    else:
        why = "%s не могут сделать ход" % NOMINATIVE[loser]
    return True, w, "Победа %s: %s." % (GENITIVE[w], why)


def get_view():
    """Всё, что нужно странице, чтобы нарисовать текущую позицию."""
    state = history[pos]
    over, w, text = _status()
    if over:
        moves = []
    else:
        moves = [list(mv) for mv in morris.legal_moves(state)]

    player = state["turn"]
    if state["hand"][morris.hand_index(player)] > 0:
        phase = "place"       # расстановка
    elif morris.can_fly(state, player):
        phase = "fly"         # полёт
    else:
        phase = "move"        # обычные шаги

    last = None
    if pos > 0:
        last = list(done[pos - 1])

    view = {
        "board": state["board"],
        "turn": player,
        "hand": state["hand"],
        "on_board": [morris.count_on_board(state["board"], morris.WHITE),
                     morris.count_on_board(state["board"], morris.BLACK)],
        "phase": phase,
        "moves": moves,
        "over": over,
        "winner": w,
        "result_text": text,
        "last_move": last,
        "move_texts": texts[:pos],
        "can_back": pos > 0,
        "can_forward": pos < len(history) - 1,
    }
    return json.dumps(view, ensure_ascii=False)


def new_game():
    """Начать новую партию."""
    global pos
    del history[:]
    del done[:]
    del texts[:]
    history.append(morris.new_game())
    pos = 0
    return get_view()


def make_move(move_json):
    """Сделать ход (в виде JSON-списка). Недопустимый ход вызывает ошибку."""
    global pos
    state = history[pos]
    over, w, text = _status()
    if over:
        raise ValueError("Партия уже закончена")
    move = tuple(json.loads(move_json))
    if not morris.is_legal(state, move):
        raise ValueError("Недопустимый ход: " + move_json)

    # Если до этого уходили назад, будущие ходы отбрасываем
    del history[pos + 1:]
    del done[pos:]
    del texts[pos:]

    history.append(morris.apply_move(state, move))
    done.append(move)
    texts.append(morris.move_to_text(move))
    pos += 1
    return get_view()


def best_move(depth):
    """Лучший ход для текущей позиции (но не делает его): подсказка и ход компьютера."""
    over, w, text = _status()
    if over:
        raise ValueError("Партия уже закончена")
    move = morris_search.best_move(history[pos], int(depth))
    return json.dumps({"move": list(move), "text": morris.move_to_text(move)},
                      ensure_ascii=False)


def evaluate(depth):
    """Оценка текущей позиции для шкалы: score (с точки зрения белых) и bar от -1 до 1."""
    over, w, text = _status()
    if over:
        score = 0
        if w:
            score = w * morris_eval.WIN_SCORE
    else:
        score = morris_search.search_score(history[pos], int(depth))
    return json.dumps({"score": score, "bar": morris_eval.to_bar(score)})


def back():
    """Шаг назад по партии."""
    global pos
    if pos > 0:
        pos -= 1
    return get_view()


def forward():
    """Шаг вперёд по партии (если до этого шли назад)."""
    global pos
    if pos < len(history) - 1:
        pos += 1
    return get_view()

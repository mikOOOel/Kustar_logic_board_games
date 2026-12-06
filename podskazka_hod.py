from checkers import Checkers


def evaluate(game):
    score = 0

    for row_index, row in enumerate(game.board):
        for col_index, piece in enumerate(row):
            if piece == 0:
                continue

            if abs(piece) == 2:
                value = 300
            else:
                value = 100
                steps_forward = 7 - row_index if piece > 0 else row_index
                value += steps_forward * 3

            if 2 <= row_index <= 5 and 2 <= col_index <= 5:
                value += 5

            score += value if piece > 0 else -value

    return score


def minimax(game, depth, alpha=float("-inf"), beta=float("inf")):
    result = game.get_result()

    if result is not None:
        return result * 100000

    if depth <= 0 and game.continue_from is None:
        return evaluate(game)

    if game.current_player == 1:
        best = float("-inf")

        for move in game.get_legal_moves():
            next_game = game.clone()
            next_game.make_move(*move)

            turn_finished = next_game.current_player != game.current_player
            next_depth = depth - 1 if turn_finished else depth
            score = minimax(next_game, next_depth, alpha, beta)

            best = max(best, score)
            alpha = max(alpha, best)
            if alpha >= beta:
                break

        return best

    best = float("inf")

    for move in game.get_legal_moves():
        next_game = game.clone()
        next_game.make_move(*move)

        turn_finished = next_game.current_player != game.current_player
        next_depth = depth - 1 if turn_finished else depth
        score = minimax(next_game, next_depth, alpha, beta)

        best = min(best, score)
        beta = min(beta, best)
        if alpha >= beta:
            break

    return best


def suggest_move(game, depth=2):
    # Возвращает лучший ход или None, если игра закончена
    if game.get_result() is not None:
        return None

    alpha, beta = float("-inf"), float("inf")
    best_move = None
    best_score = float("-inf") if game.current_player == 1 else float("inf")

    for move in game.get_legal_moves():
        next_game = game.clone()
        next_game.make_move(*move)

        turn_finished = next_game.current_player != game.current_player
        next_depth = depth - 1 if turn_finished else depth
        score = minimax(next_game, next_depth, alpha, beta)

        better_for_white = game.current_player == 1 and score > best_score
        better_for_black = game.current_player == -1 and score < best_score

        if better_for_white or better_for_black:
            best_score = score
            best_move = move
            # Reuse the best root score when searching the remaining moves.
            if game.current_player == 1:
                alpha = best_score
            else:
                beta = best_score

    return best_move


if __name__ == "__main__":
    game = Checkers()
    print("Подсказка:", suggest_move(game))
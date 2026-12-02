class Checkers:
    def __init__(self):
        #создаём доску
        self.board = [[0 for _ in range(8)] for _ in range(8)]
        self.current_player = 1
        self.continue_from = None
        self.pending_captures = set()
        self.initialize_board()
        self.position_counts = {}
        self.is_draw = False
        self.record_position()

    #проставляем шашки
    def initialize_board(self):
        for row in range(8):
            for col in range(8):
                if (row + col) % 2 == 1:
                    if row < 3:
                        self.board[row][col] = -1
                    if row >= 5:
                        self.board[row][col] = 1

    #вывод доски
    def print_board(self):
        symbols = {0: ".", 1: "w", -1: "b", 2: "W", -2: "B"}

        for row in self.board:
            for cell in row:
                print(symbols[cell], end = " ")
            print()

    #проверка можно ходить или нет
    def is_valid_simple_move(self, from_row, from_col, to_row, to_col):
        
        coords = (from_row, from_col, to_row, to_col)
        if not all(0 <= n < 8 for n in coords):
            return False

        shahka = self.board[from_row][from_col]
        if shahka != self.current_player:
            return False

        if self.board[to_row][to_col] != 0:
            return False

        if abs(to_col - from_col) != 1:
            return False

        return to_row - from_row == -shahka

    #функционал хотьбы
    def move_simple(self, from_row, from_col, to_row, to_col):
        if not self.is_valid_simple_move(from_row, from_col, to_row, to_col):
            return False

        if self.can_rubit():
            return False

        if self.continue_from is not None:
            return False

        shahka = self.board[from_row][from_col]
        self.board[to_row][to_col] = shahka
        self.board[from_row][from_col] = 0

        if shahka == 1 and to_row == 0:
            self.board[to_row][to_col] = 2
        elif shahka == -1 and to_row == 7:
            self.board[to_row][to_col] = -2

        self.current_player *= -1
        self.record_position()

        return True
    
    #Проверка может ли срубить
    def is_valid_rubit(self, from_row, from_col, to_row, to_col):
        coords = (from_row, from_col, to_row, to_col)
        if not all(0 <= n < 8 for n in coords):
            return False

        if self.continue_from is not None:
            if (from_row, from_col) != self.continue_from:
                return False

        shahka = self.board[from_row][from_col]
        if shahka != self.current_player:
            return False

        if abs(to_row - from_row) != 2 or abs(to_col - from_col) != 2:
            return False

        if self.board[to_row][to_col] != 0:
            return False

        sred_row = (from_row + to_row) // 2
        sred_col = (from_col + to_col) // 2
        if (sred_row, sred_col) in self.pending_captures:
            return False
        middle_piece = self.board[sred_row][sred_col]
        return middle_piece in (-self.current_player, -2 * self.current_player)

    #функционал рубки
    def rubit(self, from_row, from_col, to_row, to_col):
        if not self.is_valid_rubit(from_row, from_col, to_row, to_col):
            return False

        shahka = self.board[from_row][from_col]
        sred_row = (from_row + to_row) // 2
        sred_col = (from_col + to_col) // 2

        self.board[to_row][to_col] = shahka
        self.board[from_row][from_col] = 0
        self.pending_captures.add((sred_row, sred_col))

        if shahka == 1 and to_row == 0:
            self.board[to_row][to_col] = 2
        elif shahka == -1 and to_row == 7:
            self.board[to_row][to_col] = -2

        self.finish_capture_step(to_row, to_col)
        return True

    #функционал проверки наличия рубки(обязательная рубка)
    def can_rubit(self):
        for row in range(8):
            for col in range(8):
                piece = self.board[row][col]
                
                if piece == self.current_player:
                    for d_row in (-2, 2):
                        for d_col in (-2, 2):
                            to_row = row + d_row
                            to_col = col + d_col
                            if self.is_valid_rubit(row, col, to_row, to_col):
                                return True

                elif piece == 2 * self.current_player:
                    if self.can_damka_rubit_from(row, col):
                        return True
                    
        return False


    def can_rubit_cocnrete(self, row, col):
        for d_row in (-2, 2):
            for d_col in (-2, 2):
                if self.is_valid_rubit(row, col, row + d_row, col + d_col):
                    return True
        return False


    def is_valid_damka_move(self, from_row, from_col, to_row, to_col):
        if not all(0 <= n < 8 for n in (from_row, from_col, to_row, to_col)):
            return False

        if self.board[from_row][from_col] != 2 * self.current_player:
            return False

        row_distance = to_row - from_row
        col_distance = to_col - from_col

        if row_distance == 0 or abs(row_distance) != abs(col_distance):
            return False

        if self.board[to_row][to_col] != 0:
            return False

        row_step = 1 if row_distance > 0 else -1
        col_step = 1 if col_distance > 0 else -1

        for step in range(1, abs(row_distance)):
            row = from_row + step * row_step
            col = from_col + step * col_step
            if self.board[row][col] != 0:
                return False

        return True


    def move_damka(self, from_row, from_col, to_row, to_col):
        if self.continue_from is not None:
            return False
        if not self.is_valid_damka_move(from_row, from_col, to_row, to_col):
            return False
        if self.can_rubit():
            return False

        self.board[to_row][to_col] = self.board[from_row][from_col]
        self.board[from_row][from_col] = 0
        self.current_player *= -1
        self.record_position()
        return True


    def damka_capture(self, from_row, from_col, to_row, to_col):
        if not all(0 <= n < 8 for n in (from_row, from_col, to_row, to_col)):
            return None

        if self.continue_from is not None:
            if (from_row, from_col) != self.continue_from:
                return None

        if self.board[from_row][from_col] != 2 * self.current_player:
            return None
        if self.board[to_row][to_col] != 0:
            return None

        d_row = to_row - from_row
        d_col = to_col - from_col
        if d_row == 0 or abs(d_row) != abs(d_col):
            return None

        row_step = 1 if d_row > 0 else -1
        col_step = 1 if d_col > 0 else -1
        target = None

        for step in range(1, abs(d_row)):
            row = from_row + step * row_step
            col = from_col + step * col_step
            if (row, col) in self.pending_captures:
                return None
            piece = self.board[row][col]

            if piece == 0:
                continue
            if piece * self.current_player > 0 or target is not None:
                return None
            target = (row, col)

        return target


    def can_damka_rubit_from(self, row, col):
        for to_row in range(8):
            for to_col in range(8):
                if self.damka_capture(row, col, to_row, to_col) is not None:
                    return True

        return False


    def rubit_damka(self, from_row, from_col, to_row, to_col):
        target = self.damka_capture(from_row, from_col, to_row, to_col)
        if target is None:
            return False

        self.board[to_row][to_col] = self.board[from_row][from_col]
        self.board[from_row][from_col] = 0
        self.pending_captures.add(target)

        self.finish_capture_step(to_row, to_col)
        return True


    def get_capture_moves(self):
        moves = []

        for row in range(8):
            for col in range(8):
                piece = self.board[row][col]
                if piece * self.current_player <= 0:
                    continue
                if self.continue_from is not None:
                    if (row, col) != self.continue_from:
                        continue

                if abs(piece) == 1:
                    for d_row in (-2, 2):
                        for d_col in (-2, 2):
                            to_row = row + d_row
                            to_col = col + d_col
                            if self.is_valid_rubit(row, col, to_row, to_col):
                                moves.append((row, col, to_row, to_col))

                else:
                    for to_row in range(8):
                        for to_col in range(8):
                            if self.damka_capture(row, col, to_row, to_col) is not None:
                                moves.append((row, col, to_row, to_col))

        return moves


    def get_legal_moves(self):
        captures = self.get_capture_moves()
        if captures:
            return captures

        if self.continue_from is not None:
            return []

        moves = []
        for row in range(8):
            for col in range(8):
                piece = self.board[row][col]

                if piece == self.current_player:
                    for d_col in (-1, 1):
                        to_row = row - piece
                        to_col = col + d_col
                        if self.is_valid_simple_move(row, col, to_row, to_col):
                            moves.append((row, col, to_row, to_col))

                elif piece == 2 * self.current_player:
                    for to_row in range(8):
                        for to_col in range(8):
                            if self.is_valid_damka_move(row, col, to_row, to_col):
                                moves.append((row, col, to_row, to_col))

        return moves

    def make_move(self, from_row, from_col, to_row, to_col):
        if self.get_result() is not None:
            return False
        move = (from_row, from_col, to_row, to_col)
        if move not in self.get_legal_moves():
            return False

        piece = self.board[from_row][from_col]

        if abs(piece) == 1:
            if abs(to_row - from_row) == 2:
                return self.rubit(from_row, from_col, to_row, to_col)
            return self.move_simple(from_row, from_col, to_row, to_col)

        if self.damka_capture(from_row, from_col, to_row, to_col) is not None:
            return self.rubit_damka(from_row, from_col, to_row, to_col)
        return self.move_damka(from_row, from_col, to_row, to_col)


    def get_winner(self):
        if self.get_legal_moves():
            return None
        return -self.current_player


    def get_state(self):
        return (
            tuple(sorted(self.pending_captures)),
            tuple(tuple(row) for row in self.board),
            self.current_player,
            self.continue_from,
        )

    def clone(self):
        from copy import deepcopy
        return deepcopy(self)


    def finish_capture_step(self, to_row, to_col):
        self.continue_from = None

        if abs(self.board[to_row][to_col]) == 2:
            more_captures = self.can_damka_rubit_from(to_row, to_col)
        else:
            more_captures = self.can_rubit_cocnrete(to_row, to_col)

        if more_captures:
            self.continue_from = (to_row, to_col)
        else:
            for row, col in self.pending_captures:
                self.board[row][col] = 0
            self.pending_captures.clear()
            self.current_player *= -1
            self.record_position()


    def position_key(self):
        return (
            tuple(tuple(row) for row in self.board),
            self.current_player,
        )

    def record_position(self):
        key = self.position_key()
        self.position_counts[key] = self.position_counts.get(key, 0) + 1
        if self.position_counts[key] >= 3:
            self.is_draw = True

    def get_result(self):
        winner = self.get_winner()
        if winner is not None:
            return winner
        if self.is_draw:
            return 0
        return None




if __name__ == "__main__":
    game = Checkers()
    print(len(game.get_legal_moves()))
    print(game.make_move(5, 0, 4, 1))
    print(game.current_player)
    game.print_board()

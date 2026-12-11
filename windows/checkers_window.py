import asyncio

from PyQt6.QtWidgets import (
    QVBoxLayout, QGridLayout, QFrame, QApplication, QPushButton
)
from PyQt6.QtCore import (
    Qt, QRectF, QPointF
)
from PyQt6.QtGui import (
    QFontDatabase, QPainter, QColor, QPen, QPolygonF
)

from qasync import asyncSlot

from engines import checkers_ai
from engines.checkers import Checkers
from filling.accounts import CHECKERS
from windows.game_window import GameWindow


import glob
import os
import sys


def game_to_dict(game):
    return {
        "board": [row[:] for row in game.board],
        "current_player": game.current_player,
        "continue_from": list(game.continue_from) if game.continue_from else None,
        "pending_captures": [list(cell) for cell in game.pending_captures],
        "positions": [
            {
                "board": [list(row) for row in key[0]],
                "player": key[1],
                "count": count,
            }
            for key, count in game.position_counts.items()
        ],
        "is_draw": game.is_draw,
    }


def game_from_dict(data):
    game = Checkers()
    game.board = [list(row) for row in data["board"]]
    game.current_player = data["current_player"]

    continue_from = data.get("continue_from")
    game.continue_from = tuple(continue_from) if continue_from else None
    game.pending_captures = {
        tuple(cell) for cell in data.get("pending_captures", [])
    }

    saved_positions = data.get("positions")
    if saved_positions is None:
        game.position_counts = {}
        game.is_draw = False
        game.record_position()
    else:
        game.position_counts = {}
        for entry in saved_positions:
            key = (
                tuple(tuple(row) for row in entry["board"]),
                entry["player"],
            )
            game.position_counts[key] = entry["count"]
        game.is_draw = data.get("is_draw", False)

    return game


def cell_name(row, col):
    return f"{chr(ord('a') + col)}{8 - row}"


class CheckerCell(QPushButton):
    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self.value = 0
        self.is_selected = False
        self.is_target = False

    def set_value(self, value):
        self.value = value
        self.update()

    def clear_highlights(self):
        self.is_selected = False
        self.is_target = False
        self.update()

    def draw_crown(self, painter, cx, cy, radius):
        width = radius * 0.98
        height = radius * 0.62
        left = cx - width / 2
        right = cx + width / 2
        top = cy - height / 2
        bottom = cy + height / 2

        points = [
            QPointF(left, bottom),
            QPointF(left, top + height * 0.32),
            QPointF(left, top),
            QPointF(left + width * 0.26, top + height * 0.54),
            QPointF(cx, top - height * 0.06),
            QPointF(right - width * 0.26, top + height * 0.54),
            QPointF(right, top),
            QPointF(right, top + height * 0.32),
            QPointF(right, bottom),
        ]

        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)

        painter.setBrush(QColor(0, 0, 0, 40))
        painter.drawPolygon(QPolygonF([
            QPointF(point.x(), point.y() + 1.4) for point in points
        ]))

        if self.value > 0:
            crown_color = QColor("#14213d")
            jewel_color = QColor("#f4f0e6")
        else:
            crown_color = QColor("#f4f0e6")
            jewel_color = QColor("#14213d")

        painter.setBrush(crown_color)
        painter.drawPolygon(QPolygonF(points))

        painter.setBrush(jewel_color)
        jewel = radius * 0.06
        for tip in (
            QPointF(left, top),
            QPointF(cx, top - height * 0.06),
            QPointF(right, top),
        ):
            painter.drawEllipse(tip, jewel, jewel)

        painter.restore()

    def paintEvent(self, event):
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        if self.is_selected:
            painter.setPen(QPen(QColor("#f4f0e6"), 3))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(self.rect().adjusted(2, 2, -3, -3))

        if self.is_target:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(244, 240, 230, 210))
            painter.drawEllipse(self.rect().center(), 9, 9)

        if self.value == 0:
            painter.end()
            return

        painter.setPen(Qt.PenStyle.NoPen)

        w = self.width()
        h = self.height()
        cx = w / 2
        cy = h / 2
        radius = min(w, h) * 0.36

        if self.value > 0:
            fill = QColor(self.theme["light"])
            rim = QColor(self.theme["light_rim"])
            highlight = QColor(255, 255, 255, 120)
        else:
            fill = QColor(self.theme["dark"])
            rim = QColor(self.theme["dark_rim"])
            highlight = QColor(255, 255, 255, 140)

        painter.setBrush(QColor(0, 0, 0, 45))
        painter.drawEllipse(QRectF(
            cx - radius, cy - radius + 2,
            radius * 2, radius * 2
        ))

        painter.setBrush(rim)
        painter.drawEllipse(QRectF(
            cx - radius, cy - radius,
            radius * 2, radius * 2
        ))

        inner = radius - 5
        painter.setBrush(fill)
        painter.drawEllipse(QRectF(
            cx - inner, cy - inner,
            inner * 2, inner * 2
        ))

        painter.setBrush(highlight)
        painter.drawEllipse(QRectF(
            cx - radius * 0.55, cy - radius * 0.62,
            radius * 0.62, radius * 0.42
        ))

        if abs(self.value) == 2:
            self.draw_crown(painter, cx, cy, radius)

        painter.end()


class CheckersWindow(GameWindow):
    GAME_KEY = CHECKERS
    TITLE = "Шашки"
    WINDOW_OBJECT = "checkersWindow"
    BOARD_ROWS = 8
    BOARD_COLS = 8
    BOARD_CONTENT = 592
    HAS_LEVELS = True
    LEVEL_DEPTHS = (2, 3, 4, 5)

    def __init__(self, store=None, user_name=None):
        self.legal_moves = []
        self._computer_search = None
        self._hint_in_progress = False
        super().__init__(store, user_name)

    def create_board(self, host):
        board_layout = QVBoxLayout(host)
        board_layout.setContentsMargins(0, 0, 0, 0)
        board_layout.setSpacing(0)

        self.board_frame = QFrame()
        self.board_frame.setObjectName("boardFrame")

        self.board_grid = QGridLayout(self.board_frame)
        self.board_grid.setContentsMargins(0, 0, 0, 0)
        self.board_grid.setSpacing(0)

        self.cells = {}
        cell_size = 74
        for row in range(8):
            for col in range(8):
                cell = CheckerCell(self.theme)
                cell.setFixedSize(cell_size, cell_size)
                cell.setFlat(True)
                cell.setFocusPolicy(Qt.FocusPolicy.NoFocus)
                cell.setCursor(Qt.CursorShape.PointingHandCursor)
                cell.setObjectName(
                    "darkCell" if (row + col) % 2 == 1 else "lightCell"
                )
                self.cells[(row, col)] = cell
                cell.clicked.connect(
                    lambda _, r=row, c=col: self.on_cell_clicked(r, c)
                )
                self.board_grid.addWidget(cell, row, col)

        board_layout.addWidget(
            self.board_frame, alignment=Qt.AlignmentFlag.AlignCenter
        )

    def new_game_state(self):
        return Checkers()

    def clone_state(self):
        return self.game.clone()

    def clone_state_value(self, state):
        return state.clone()

    def state_to_data(self, state):
        return game_to_dict(state)

    def state_from_data(self, data):
        return game_from_dict(data)

    def current_player(self):
        return self.game.current_player

    def get_result(self):
        return self.game.get_result()

    def has_pending_continuation(self):
        return self.game.continue_from is not None

    def on_continuation_ready(self):
        self.select_continuation()

    def set_board_enabled(self, enabled):
        self.board_frame.setEnabled(enabled)

    def coordinate_numbers(self):
        if self.human_side == -1:
            return [str(number) for number in range(1, 9)]
        return [str(number) for number in range(8, 0, -1)]

    def coordinate_letters(self):
        if self.human_side == -1:
            return "hgfedcba"
        return "abcdefgh"

    def to_display(self, row, col):
        if self.human_side == -1:
            return 7 - row, 7 - col
        return row, col

    def from_display(self, row, col):
        if self.human_side == -1:
            return 7 - row, 7 - col
        return row, col

    def render_pieces(self):
        if self.game is None or not hasattr(self, "cells"):
            return

        white_count = 0
        black_count = 0

        for row in range(8):
            for col in range(8):
                value = self.game.board[row][col]
                display_row, display_col = self.to_display(row, col)
                cell = self.cells[(display_row, display_col)]

                cell.set_value(value)

                if value > 0:
                    white_count += 1
                elif value < 0:
                    black_count += 1

        self.label_white_info.setText(f"Белые: {white_count}")
        self.label_black_info.setText(f"Чёрные: {black_count}")
        self.update_eval()

    def evaluate_position(self):
        result = self.get_result()
        if result is not None:
            return 0.0 if result == 0 else float(result)
        return checkers_ai.to_bar(checkers_ai.evaluate(self.game))

    def on_cell_clicked(self, display_row, display_col):
        if self.history_index < len(self.state_history) - 1:
            return
        if self.game.get_result() is not None:
            return
        if (
            self.human_side is not None
            and self.game.current_player != self.human_side
        ):
            return

        row, col = self.from_display(display_row, display_col)

        if self.selected == (row, col):
            self.clear_selection()
            return

        if self.selected is not None:
            target_move = None
            for move in self.legal_moves:
                if move[2] == row and move[3] == col:
                    target_move = move
                    break

            if target_move is not None:
                self.apply_move(target_move)
                return

        piece = self.game.board[row][col]
        if piece != 0 and piece * self.game.current_player > 0:
            moves = [
                move for move in self.game.get_legal_moves()
                if (move[0], move[1]) == (row, col)
            ]

            if moves:
                self.selected = (row, col)
                self.legal_moves = moves
                self.update_highlights()
            else:
                self.clear_selection()
                self.status_label.setText(
                    "У этой фишки нет ходов. Возможно, нужно бить другой!"
                )
            return

        self.clear_selection()

    def select_continuation(self):
        if self.game.continue_from is None:
            return

        row, col = self.game.continue_from
        moves = [
            move for move in self.game.get_legal_moves()
            if (move[0], move[1]) == (row, col)
        ]
        if moves:
            self.selected = (row, col)
            self.legal_moves = moves
            self.update_highlights()

    def update_highlights(self, force_targets=False):
        for cell in self.cells.values():
            cell.clear_highlights()

        if self.selected:
            row, col = self.selected
            display_row, display_col = self.to_display(row, col)
            self.cells[(display_row, display_col)].is_selected = True

        if not (self.show_move_hints or force_targets):
            return

        for move in self.legal_moves:
            row, col = move[2], move[3]
            display_row, display_col = self.to_display(row, col)
            self.cells[(display_row, display_col)].is_target = True

    def clear_selection(self):
        self.selected = None
        self.legal_moves = []
        if not hasattr(self, "cells"):
            return
        for cell in self.cells.values():
            cell.clear_highlights()

    def update_ui_after_move(self, from_row, from_col, to_row, to_col):
        from_str = cell_name(from_row, from_col)
        to_str = cell_name(to_row, to_col)

        is_capture = abs(to_row - from_row) > 1
        separator = "x" if is_capture else "-"
        move_str = f"{from_str}{separator}{to_str}"

        if is_capture and self.history_list.count() > 0:
            last_item = self.history_list.item(self.history_list.count() - 1)
            last_text = last_item.text()

            if last_text.endswith(from_str):
                last_item.setText(f"{last_text}x{to_str}")
                self.last_move_label.setText(
                    f"{self.last_move_label.text()}x{to_str}"
                )
            else:
                self.last_move_label.setText(move_str)
                self.history_list.addItem(
                    f"{self.history_list.count() + 1}. {move_str}"
                )
        else:
            self.last_move_label.setText(move_str)
            self.history_list.addItem(
                f"{self.history_list.count() + 1}. {move_str}"
            )

        self.history_list.scrollToBottom()

        if self.game.continue_from is not None:
            self.status_label.setText("Продолжайте взятие!")
        else:
            self.status_label.setText(self.turn_text())

        self.record_state()
        self.check_game_over()

    @asyncSlot()
    async def computer_move(self):
        if self.history_index != len(self.state_history) - 1:
            return
        if self.get_result() is not None:
            return
        if self.human_side is not None and self.current_player() == self.human_side:
            return

        position = self.game.get_state()
        pending = self._computer_search
        if pending is not None and pending[1] is self.game and pending[2] == position:
            return

        token = object()
        game_copy = self.game.clone()
        depth = max(1, self.level_depth())

        self._computer_search = (token, self.game, position)
        self.status_label.setText("Компьютер думает…")

        try:
            loop = asyncio.get_running_loop()
            move = await loop.run_in_executor(
                None, checkers_ai.suggest_move, game_copy, depth
            )
        except Exception as error:
            self._finish_computer_move(token, None, str(error))
        else:
            self._finish_computer_move(token, move, None)

    
    def _finish_computer_move(self, token, move, error):
        pending = self._computer_search
        if pending is None or pending[0] is not token:
            return

        self._computer_search = None
        _, original_game, position = pending

        if (
            not self.isVisible()
            or self.game is not original_game
            or self.history_index != len(self.state_history) - 1
            or self.game.get_state() != position
        ):
            return

        if error is not None:
            self.status_label.setText(f"Ошибка поиска: {error}")
            return

        if move is None or move not in self.game.get_legal_moves():
            self.status_label.setText(self.turn_text())
            return

        self.apply_move(move)

        if (
            self.human_side is not None
            and self.current_player() != self.human_side
            and self.has_pending_continuation()
            and self.get_result() is None
        ):
            self.computer_timer.start(100)

    @asyncSlot()
    async def show_hint(self):
        if self._hint_in_progress:
            return
        if self.history_index != len(self.state_history) - 1:
            return
        if self.get_result() is not None:
            return
        if self.human_side is not None and self.current_player() != self.human_side:
            return

        game = self.game
        position = game.get_state()
        game_copy = game.clone()
        depth = max(1, self.level_depth())

        self._hint_in_progress = True
        self.status_label.setText("Ищу подсказку…")

        try:
            loop = asyncio.get_running_loop()
            move = await loop.run_in_executor(
                None, checkers_ai.suggest_move, game_copy, depth
            )
        finally:
            self._hint_in_progress = False

        if (
            not self.isVisible()
            or self.game is not game
            or self.history_index != len(self.state_history) - 1
            or self.game.get_state() != position
        ):
            return

        if move is None:
            self.status_label.setText("Подсказка недоступна")
            return

        self.highlight_hint(move)
        self.status_label.setText(self.hint_text(move))
        
    def find_hint_move(self):
        moves = self.game.get_legal_moves()
        if not moves:
            return None
        return checkers_ai.suggest_move(
            self.game, max(1, self.level_depth())
        )

    def highlight_hint(self, move):
        from_row, from_col, _, _ = move
        self.selected = (from_row, from_col)
        self.legal_moves = [move]
        self.update_highlights(force_targets=True)

    def hint_text(self, move):
        from_row, from_col, to_row, to_col = move
        return (
            f"Подсказка: {cell_name(from_row, from_col)} → "
            f"{cell_name(to_row, to_col)}"
        )

    def move_text(self, move):
        from_row, from_col, to_row, to_col = move
        return f"{cell_name(from_row, from_col)}-{cell_name(to_row, to_col)}"

    def apply_move(self, move):
        from_row, from_col, to_row, to_col = move

        player = "white" if self.game.current_player == 1 else "black"
        piece = self.game.board[from_row][from_col]
        captured = None
        if abs(to_row - from_row) == 2 and abs(to_col - from_col) == 2:
            if abs(piece) == 1:
                captured = (
                    (from_row + to_row) // 2,
                    (from_col + to_col) // 2,
                )
            else:
                target = self.game.damka_capture(
                    from_row, from_col, to_row, to_col
                )
                captured = tuple(target) if target is not None else None

        if not self.game.make_move(from_row, from_col, to_row, to_col):
            return

        move_text = self.move_text(move)
        if captured is not None:
            move_text = move_text.replace("-", "x")

        promoted = abs(piece) == 1 and (
            (piece == 1 and to_row == 0) or (piece == -1 and to_row == 7)
        )
        if captured is not None:
            move_type = "capture"
        elif promoted:
            move_type = "promotion"
        else:
            move_type = "move"

        self.db_moves.append({
            "player": player,
            "move_type": move_type,
            "from_pos": from_row * 8 + from_col,
            "to_pos": to_row * 8 + to_col,
            "captured_pos": (
                captured[0] * 8 + captured[1]
                if captured is not None else None
            ),
            "move_text": move_text,
            "board_state": self.state_to_data(self.game),
        })

        self.render_pieces()
        self.clear_selection()
        self.update_ui_after_move(from_row, from_col, to_row, to_col)
        self.select_continuation()
        self.maybe_start_computer()


if __name__ == "__main__":
    app = QApplication(sys.argv)

    for font_path in glob.glob(os.path.join("assets/fonts", "*.ttf")):
        QFontDatabase.addApplicationFont(os.path.abspath(font_path))

    window = CheckersWindow()
    window.showFullScreen()
    sys.exit(app.exec())

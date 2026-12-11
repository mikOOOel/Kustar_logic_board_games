import asyncio

from qasync import asyncSlot


from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QApplication
)
from PyQt6.QtCore import Qt, QPointF, pyqtSignal
from PyQt6.QtGui import (
    QFontDatabase, QPainter, QColor, QPen, QPolygonF
)

from engines import morris, morris_eval, morris_search
from filling.accounts import MILL
from windows.game_window import GameWindow

import glob
import os
import sys


class MillBoard(QWidget):
    point_clicked = pyqtSignal(int)

    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self.state = None
        self.selected = None
        self.targets = set()
        self.removable = set()
        self.hovered = None

        self.setObjectName("millBoard")
        self.setFixedSize(592, 592)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)

    def set_state(self, state, selected, targets, removable):
        self.state = state
        self.selected = selected
        self.targets = set(targets)
        self.removable = set(removable)
        self.update()

    def set_highlights(self, selected, targets, removable):
        self.selected = selected
        self.targets = set(targets)
        self.removable = set(removable)
        self.update()

    def point_center(self, index):
        name = morris.POINT_NAMES[index]
        column = ord(name[0]) - ord("a")
        row = 7 - int(name[1])
        cell = self.width() / 7
        return QPointF(
            (column + 0.5) * cell,
            (row + 0.5) * cell
        )

    def point_at(self, position):
        cell = self.width() / 7
        limit = cell * 0.46
        best = None
        best_distance = limit * limit

        for index in range(24):
            center = self.point_center(index)
            dx = center.x() - position.x()
            dy = center.y() - position.y()
            distance = dx * dx + dy * dy
            if distance <= best_distance:
                best_distance = distance
                best = index

        return best

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            point = self.point_at(event.position())
            if point is not None:
                self.point_clicked.emit(point)
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        point = self.point_at(event.position())
        if point != self.hovered:
            self.hovered = point
            self.update()
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self.hovered is not None:
            self.hovered = None
            self.update()
        super().leaveEvent(event)

    def draw_piece(self, painter, center, radius, value):
        if value > 0:
            fill = QColor(self.theme["light"])
            rim = QColor(self.theme["light_rim"])
            highlight = QColor(255, 255, 255, 120)
        else:
            fill = QColor(self.theme["dark"])
            rim = QColor(self.theme["dark_rim"])
            highlight = QColor(255, 255, 255, 140)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 45))
        painter.drawEllipse(
            QPointF(center.x(), center.y() + 2), radius, radius
        )

        painter.setBrush(rim)
        painter.drawEllipse(center, radius, radius)

        inner = radius - 5
        painter.setBrush(fill)
        painter.drawEllipse(center, inner, inner)

        painter.setBrush(highlight)
        painter.drawEllipse(
            QPointF(
                center.x() - radius * 0.24,
                center.y() - radius * 0.41
            ),
            radius * 0.31,
            radius * 0.21
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.fillRect(self.rect(), QColor("#f4f0e6"))

        line_pen = QPen(QColor("#14213d"))
        line_pen.setWidth(6)
        line_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        line_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(line_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        for ring in range(3):
            base = ring * 8
            points = [
                self.point_center(base + offset) for offset in range(8)
            ]
            painter.drawPolygon(QPolygonF(points))

        for point in (1, 3, 5, 7):
            painter.drawLine(
                self.point_center(point),
                self.point_center(point + 16)
            )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#14213d"))
        for point in range(24):
            painter.drawEllipse(self.point_center(point), 6, 6)

        target_color = QColor("#9fb982")
        for point in self.targets:
            center = self.point_center(point)
            painter.setPen(QPen(QColor("#f4f0e6"), 2))
            painter.setBrush(target_color)
            painter.drawEllipse(center, 10, 10)

        if self.state is not None:
            radius = self.width() / 7 * 0.34
            for point, value in enumerate(self.state["board"]):
                if value != 0:
                    self.draw_piece(
                        painter, self.point_center(point), radius, value
                    )

        painter.setBrush(Qt.BrushStyle.NoBrush)

        if self.selected is not None:
            painter.setPen(QPen(QColor("#14213d"), 3))
            painter.drawEllipse(
                self.point_center(self.selected),
                self.width() / 7 * 0.40,
                self.width() / 7 * 0.40
            )

        for point in self.removable:
            painter.setPen(QPen(QColor("#e2725b"), 3))
            painter.drawEllipse(
                self.point_center(point),
                self.width() / 7 * 0.40,
                self.width() / 7 * 0.40
            )

        if self.hovered in self.targets:
            painter.setPen(QPen(QColor("#f4f0e6"), 2))
            painter.setBrush(QColor(159, 185, 130, 150))
            painter.drawEllipse(self.point_center(self.hovered), 12, 12)

        painter.end()


class MillWindow(GameWindow):
    GAME_KEY = MILL
    TITLE = "Мельница"
    WINDOW_OBJECT = "millWindow"
    BOARD_ROWS = 7
    BOARD_COLS = 7
    BOARD_CONTENT = 592
    HAS_LEVELS = True
    LEVEL_DEPTHS = (2, 3, 4, 5)

    def __init__(self, store=None, user_name=None):
        self.targets = set()
        self.removable = set()
        self.pending_moves = []
        self._searching_game = None
        super().__init__(store, user_name)

    def create_board(self, host):
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.board_widget = MillBoard(self.theme)
        self.board_widget.point_clicked.connect(self.on_point_clicked)
        layout.addWidget(
            self.board_widget, alignment=Qt.AlignmentFlag.AlignCenter
        )

    def new_game_state(self):
        return morris.new_game()

    def current_player(self):
        return self.game["turn"]

    def get_result(self):
        return morris.winner(self.game)

    def set_board_enabled(self, enabled):
        self.board_widget.setEnabled(enabled)

    def coordinate_numbers(self):
        return [str(number) for number in range(7, 0, -1)]

    def coordinate_letters(self):
        return "abcdefg"

    def render_pieces(self, force_targets=False):
        if self.game is None or not hasattr(self, "board_widget"):
            return

        targets = self.targets
        if not (self.show_move_hints or force_targets):
            targets = set()

        self.board_widget.set_state(
            self.game, self.selected, targets, self.removable
        )

        white_board = morris.count_on_board(self.game["board"], morris.WHITE)
        black_board = morris.count_on_board(self.game["board"], morris.BLACK)
        white_hand = self.game["hand"][0]
        black_hand = self.game["hand"][1]

        self.label_white_info.setText(
            f"Белые: {white_board} · в руке {white_hand}"
        )
        self.label_black_info.setText(
            f"Чёрные: {black_board} · в руке {black_hand}"
        )
        self.update_eval()

    def evaluate_position(self):
        result = self.get_result()
        if result is not None:
            if result == 0:
                return 0.0
            return 1.0 if result > 0 else -1.0

        depth = 3
        if self.HAS_LEVELS:
            depth = min(max(1, self.level_depth()), 3)

        score = morris_search.search_score(self.game, depth)
        return morris_eval.to_bar(score)

    def turn_status_text(self):
        hand = self.game["hand"][morris.hand_index(self.current_player())]
        suffix = " · расстановка" if hand > 0 else ""
        return self.turn_text() + suffix

    def start_status_text(self):
        return self.turn_status_text()

    def clear_selection(self):
        self.selected = None
        self.targets = set()
        self.removable = set()
        self.pending_moves = []
        if hasattr(self, "board_widget"):
            self.board_widget.set_highlights(None, set(), set())

    def choose_candidate(self, candidates):
        if len(candidates) == 1:
            self.apply_move(candidates[0])
            return

        self.pending_moves = candidates
        self.removable = {move[-1] for move in candidates}
        self.targets = set()
        if candidates[0][0] == "move":
            self.selected = candidates[0][2]
        self.render_pieces()
        self.status_label.setText("Снимите фишку соперника")

    def on_point_clicked(self, point):
        if self.history_index < len(self.state_history) - 1:
            return
        if self.get_result() is not None:
            return
        if self.human_side is not None and self.current_player() != self.human_side:
            return

        if self.removable:
            for move in self.pending_moves:
                if move[-1] == point:
                    self.apply_move(move)
                    return
            self.status_label.setText("Снимите фишку соперника")
            return

        moves = morris.legal_moves(self.game)
        hand = self.game["hand"][morris.hand_index(self.current_player())]

        if hand > 0:
            candidates = [
                move for move in moves
                if move[0] == "put" and move[1] == point
            ]
            if candidates:
                self.choose_candidate(candidates)
            return

        if self.selected is None:
            if self.game["board"][point] != self.current_player():
                return

            own_moves = [
                move for move in moves
                if move[0] == "move" and move[1] == point
            ]
            if not own_moves:
                self.status_label.setText("У этой фишки нет ходов")
                return

            self.selected = point
            self.targets = {move[2] for move in own_moves}
            self.removable = set()
            self.pending_moves = []
            self.render_pieces()
            self.status_label.setText(
                f"Выбрана точка {morris.POINT_NAMES[point]}"
            )
            return

        if point == self.selected:
            self.clear_selection()
            self.render_pieces()
            self.status_label.setText(self.turn_status_text())
            return

        if self.game["board"][point] == self.current_player():
            own_moves = [
                move for move in moves
                if move[0] == "move" and move[1] == point
            ]
            if own_moves:
                self.selected = point
                self.targets = {move[2] for move in own_moves}
                self.removable = set()
                self.pending_moves = []
                self.render_pieces()
                self.status_label.setText(
                    f"Выбрана точка {morris.POINT_NAMES[point]}"
                )
            return

        candidates = [
            move for move in moves
            if move[0] == "move"
            and move[1] == self.selected
            and move[2] == point
        ]
        if candidates:
            self.choose_candidate(candidates)


    @asyncSlot()
    async def show_hint(self):
        await self._search_move(hint=True)

    @asyncSlot()
    async def computer_move(self):
        await self._search_move(hint=False)

    async def _search_move(self, *, hint):
        if self.history_index != len(self.state_history) - 1:
            return
        if self.get_result() is not None or self.pending_moves:
            return

        if self.human_side is not None:
            human_turn = self.current_player() == self.human_side
            if human_turn != hint:
                return

        game = self.game
        if self._searching_game is game:
            return

        position = self.clone_state()
        depth = max(1, self.level_depth())
        self._searching_game = game
        self.status_label.setText(
            "Ищу подсказку…" if hint else "Компьютер думает…"
        )

        error = None
        try:
            loop = asyncio.get_running_loop()
            move = await loop.run_in_executor(
                None, morris_search.best_move, position, depth
            )
        except Exception as exc:
            error = exc
        finally:
            if self._searching_game is game:
                self._searching_game = None

        if (
            not self.isVisible()
            or self.game is not game
            or self.game != position
            or self.history_index != len(self.state_history) - 1
            or self.pending_moves
        ):
            return

        if error is not None:
            self.status_label.setText(f"Ошибка поиска: {error}")
            return

        if move not in morris.legal_moves(self.game):
            self.status_label.setText(self.turn_status_text())
            return

        if hint:
            self.highlight_hint(move)
            self.status_label.setText(self.hint_text(move))
        else:
            self.apply_move(move)

    def find_hint_move(self):
        moves = morris.legal_moves(self.game)
        if not moves:
            return None
        return morris_search.best_move(self.game, max(1, self.level_depth()))

    def highlight_hint(self, move):
        self.pending_moves = []
        self.removable = set()

        if move[0] == "put":
            self.selected = None
            self.targets = {move[1]}
            if move[2] is not None:
                self.removable = {move[2]}
        else:
            self.selected = move[1]
            self.targets = {move[2]}
            if move[3] is not None:
                self.removable = {move[3]}

        self.render_pieces(force_targets=True)

    def move_text(self, move):
        return morris.move_to_text(move)

    def apply_move(self, move):
        player = "white" if self.game["turn"] == morris.WHITE else "black"
        if move[0] == "put":
            from_pos = None
            to_pos = move[1]
            captured_pos = move[2]
            move_type = "place"
        else:
            from_pos = move[1]
            to_pos = move[2]
            captured_pos = move[3]
            move_type = "move"

        self.game = morris.apply_move(self.game, move)
        self.db_moves.append({
            "player": player,
            "move_type": move_type,
            "from_pos": from_pos,
            "to_pos": to_pos,
            "captured_pos": captured_pos,
            "move_text": morris.move_to_text(move),
            "board_state": self.clone_state(),
        })

        self.clear_selection()
        self.render_pieces()
        self.push_move_text(morris.move_to_text(move))

        self.record_state()
        result = self.check_game_over()
        if result is None:
            self.status_label.setText(self.turn_status_text())

        self.maybe_start_computer()


if __name__ == "__main__":
    app = QApplication(sys.argv)

    for font_path in glob.glob(os.path.join("assets/fonts", "*.ttf")):
        QFontDatabase.addApplicationFont(os.path.abspath(font_path))

    window = MillWindow()
    window.showFullScreen()
    sys.exit(app.exec())

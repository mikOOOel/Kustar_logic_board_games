from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QGridLayout, QFrame, QLabel,
    QPushButton, QComboBox, QCheckBox, QListWidget, QMessageBox
)
from PyQt6.QtCore import Qt, QRectF, QPointF, QTimer
from PyQt6.QtGui import QPainter, QColor, QPen, QPainterPath

from games_vvs.style.theme import current_theme
from games_vvs.filling.accounts import UserStore
from games_vvs.filling.app_settings import move_hints_enabled
from games_vvs.database.storage import now_iso, seconds_between

import copy


def split_sizes(total, count):
    sizes = []
    previous = 0
    for index in range(1, count + 1):
        current = round(total * index / count)
        sizes.append(current - previous)
        previous = current
    return sizes


class EvalBar(QFrame):
    def __init__(self, theme):
        super().__init__()
        self.theme = theme
        self.value = 0.0
        self.player = 1
        self.setObjectName("evalBar")
        self.setFixedWidth(12)

    def set_value(self, value):
        self.value = max(-1.0, min(1.0, value))
        self.update()

    def set_player(self, player):
        self.player = player
        self.update()

    def paintEvent(self, event):
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        center_y = rect.center().y()
        half = rect.height() / 2
        boundary = center_y - self.player * self.value * half

        light_color = QColor(self.theme["bar_light"])
        dark_color = QColor(self.theme["bar_dark"])

        if self.player == 1:
            top_color = dark_color
            bottom_color = light_color
        else:
            top_color = light_color
            bottom_color = dark_color

        clip = QPainterPath()
        clip.addRoundedRect(rect, 6, 6)
        painter.setClipPath(clip)

        painter.fillRect(
            QRectF(rect.left(), rect.top(), rect.width(), boundary - rect.top()),
            top_color
        )
        painter.fillRect(
            QRectF(rect.left(), boundary, rect.width(), rect.bottom() - boundary),
            bottom_color
        )

        painter.setClipping(False)

        pen = QPen(QColor("#d8cfbd"))
        pen.setWidth(1)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, 6, 6)

        pen = QPen(QColor(20, 33, 61, 90))
        pen.setWidth(1)
        pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.drawLine(
            QPointF(rect.left(), center_y),
            QPointF(rect.right(), center_y)
        )

        painter.end()


class BoardOverlay(QWidget):
    def __init__(self, radius, thickness):
        super().__init__()
        self.radius = radius
        self.thickness = thickness
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect())

        outer = QPainterPath()
        outer.addRoundedRect(rect, self.radius, self.radius)

        inner_rect = rect.adjusted(
            self.thickness, self.thickness,
            -self.thickness, -self.thickness
        )
        inner = QPainterPath()
        inner.addRoundedRect(
            inner_rect,
            self.radius - self.thickness,
            self.radius - self.thickness
        )

        ring = outer.subtracted(inner)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#14213d"))
        painter.drawPath(ring)
        painter.end()


class GameWindow(QWidget):
    GAME_KEY = ""
    TITLE = ""
    WINDOW_OBJECT = "gameWindow"
    BOARD_ROWS = 8
    BOARD_COLS = 8
    BOARD_CONTENT = 592
    HAS_LEVELS = False
    LEVEL_DEPTHS = (2, 3, 4, 5)

    def __init__(self, store=None, user_name=None):
        super().__init__()

        self.store = store if store is not None else UserStore()
        self.user_name = user_name
        self.result_recorded = False
        self.theme = current_theme()
        self.selected = None
        self.game = None
        self.human_side = None
        self.show_move_hints = move_hints_enabled()

        self.computer_timer = QTimer(self)
        self.computer_timer.setSingleShot(True)
        self.computer_timer.timeout.connect(self.computer_move)

        self.setObjectName(self.WINDOW_OBJECT)
        self.setWindowTitle(f"{self.TITLE} - KUSTAR")
        self.setMinimumSize(1200, 880)

        self.db_moves = []
        self.db_game_id = None
        self.db_started_at = now_iso()
        self.state_history = []
        self.history_index = 0

        self.setStyleSheet(open("style.qss", encoding="utf-8").read())

        self.create_widgets()
        self.create_layouts()

        self.game = self.new_game_state()
        self.human_side = self.selected_human_side()
        self.state_history = [self.clone_state()]
        self.history_index = 0
        self.update_coordinates()
        self.update_eval_perspective()
        self.update_saved_count()
        self.status_label.setText(self.start_status_text())
        self.render_pieces()
        self.refresh_controls()

    def create_widgets(self):
        self.eval_column = QWidget()
        self.eval_column.setObjectName("evalColumn")
        self.eval_column.setFixedWidth(64)
        self.eval_column.setFixedHeight(620)

        eval_layout = QVBoxLayout(self.eval_column)
        eval_layout.setContentsMargins(0, 0, 0, 0)
        eval_layout.setSpacing(6)

        scale_row = QHBoxLayout()
        scale_row.setContentsMargins(0, 0, 0, 0)
        scale_row.setSpacing(10)

        marks_layout = QVBoxLayout()
        marks_layout.setContentsMargins(0, 0, 0, 0)
        marks_layout.setSpacing(0)

        self.mark_top = QLabel("−1")
        self.mark_zero = QLabel("0")
        self.mark_bottom = QLabel("+1")
        for mark in (self.mark_top, self.mark_zero, self.mark_bottom):
            mark.setObjectName("evalMark")
            mark.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            mark.setFixedWidth(20)

        marks_layout.addWidget(self.mark_top)
        marks_layout.addStretch()
        marks_layout.addWidget(self.mark_zero)
        marks_layout.addStretch()
        marks_layout.addWidget(self.mark_bottom)

        self.eval_bar = EvalBar(self.theme)

        scale_row.addLayout(marks_layout)
        scale_row.addWidget(self.eval_bar)
        eval_layout.addLayout(scale_row, stretch=1)

        self.eval_value = QLabel("0.00")
        self.eval_value.setObjectName("evalValue")
        self.eval_value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.eval_value.setFixedHeight(18)
        eval_layout.addWidget(self.eval_value)

        self.right_column = QWidget()
        self.right_column.setObjectName("rightColumn")
        self.right_column.setFixedWidth(300)
        self.right_column.setFixedHeight(620)

        self.info_panel = QFrame()
        self.info_panel.setObjectName("sidePanel")
        info_layout = QVBoxLayout(self.info_panel)
        info_layout.setContentsMargins(16, 16, 16, 16)
        info_layout.setSpacing(8)
        self.label_white_info = QLabel("Белые: 12")
        self.label_white_info.setObjectName("panelText")
        self.label_black_info = QLabel("Чёрные: 12")
        self.label_black_info.setObjectName("panelText")
        info_layout.addWidget(self.label_white_info)
        info_layout.addWidget(self.label_black_info)

        self.last_move_panel = QFrame()
        self.last_move_panel.setObjectName("sidePanel")
        lm_layout = QVBoxLayout(self.last_move_panel)
        lm_layout.setContentsMargins(16, 16, 16, 16)
        lm_layout.setSpacing(8)
        lm_title = QLabel("Последний ход")
        lm_title.setObjectName("panelTitle")
        self.last_move_label = QLabel("—")
        self.last_move_label.setObjectName("panelText")
        lm_layout.addWidget(lm_title)
        lm_layout.addWidget(self.last_move_label)

        self.history_panel = QFrame()
        self.history_panel.setObjectName("sidePanel")
        self.history_panel.setFixedHeight(320)
        hist_layout = QVBoxLayout(self.history_panel)
        hist_layout.setContentsMargins(16, 16, 16, 16)
        hist_layout.setSpacing(8)

        hist_title = QLabel("История ходов")
        hist_title.setObjectName("panelTitle")

        self.history_list = QListWidget()
        self.history_list.setObjectName("historyList")
        self.history_list.setMinimumHeight(150)
        self.history_list.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.history_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        hist_layout.addWidget(hist_title)
        hist_layout.addWidget(self.history_list, stretch=1)

        self.saved_panel = QFrame()
        self.saved_panel.setObjectName("sidePanel")
        saved_layout = QVBoxLayout(self.saved_panel)
        saved_layout.setContentsMargins(16, 16, 16, 16)
        saved_layout.setSpacing(8)

        self.saved_label = QLabel("Сохранённые партии: 0")
        self.saved_label.setObjectName("panelText")

        self.btn_save = QPushButton("Сохранить")
        self.btn_load = QPushButton("Загрузить")
        self.btn_clear = QPushButton("Очистить")

        for button in (self.btn_save, self.btn_load, self.btn_clear):
            button.setObjectName("savedButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFixedHeight(30)

        self.btn_save.clicked.connect(self.save_game)
        self.btn_load.clicked.connect(self.load_game)
        self.btn_clear.clicked.connect(self.clear_saved_games)

        saved_buttons = QHBoxLayout()
        saved_buttons.setContentsMargins(0, 0, 0, 0)
        saved_buttons.setSpacing(6)
        saved_buttons.addWidget(self.btn_save)
        saved_buttons.addWidget(self.btn_load)
        saved_buttons.addWidget(self.btn_clear)

        saved_layout.addWidget(self.saved_label)
        saved_layout.addLayout(saved_buttons)

        self.status_label = QLabel("")
        self.status_label.setObjectName("gameStatus")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setFixedHeight(44)

        self.board_placeholder = QFrame()
        self.board_placeholder.setObjectName("boardPlaceholder")
        self.board_placeholder.setFixedSize(620, 620)

        board_layout = QVBoxLayout(self.board_placeholder)
        board_layout.setContentsMargins(14, 14, 14, 14)
        board_layout.setSpacing(0)

        self.board_content = QWidget()
        self.board_content.setFixedSize(self.BOARD_CONTENT, self.BOARD_CONTENT)
        board_layout.addWidget(
            self.board_content, alignment=Qt.AlignmentFlag.AlignCenter
        )
        self.create_board(self.board_content)

        self.board_overlay = BoardOverlay(28, 14)
        self.board_overlay.setParent(self.board_placeholder)
        self.board_overlay.setGeometry(self.board_placeholder.rect())
        self.board_overlay.raise_()

        self.board_block = QWidget()
        block_layout = QVBoxLayout(self.board_block)
        block_layout.setContentsMargins(0, 0, 0, 0)
        block_layout.setSpacing(4)

        board_row = QHBoxLayout()
        board_row.setContentsMargins(0, 0, 0, 0)
        board_row.setSpacing(6)

        numbers_column = QVBoxLayout()
        numbers_column.setContentsMargins(0, 14, 0, 0)
        numbers_column.setSpacing(0)
        self.number_labels = []
        for height in split_sizes(self.BOARD_CONTENT, self.BOARD_ROWS):
            label = QLabel("")
            label.setObjectName("boardCoord")
            label.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            label.setFixedSize(18, height)
            numbers_column.addWidget(label)
            self.number_labels.append(label)
        numbers_column.addStretch(1)

        board_row.addLayout(numbers_column)
        board_row.addWidget(self.board_placeholder)
        block_layout.addLayout(board_row)

        letters_row = QHBoxLayout()
        letters_row.setContentsMargins(38, 0, 0, 0)
        letters_row.setSpacing(0)
        self.letter_labels = []
        for width in split_sizes(self.BOARD_CONTENT, self.BOARD_COLS):
            label = QLabel("")
            label.setObjectName("boardCoord")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setFixedSize(width, 18)
            letters_row.addWidget(label)
            self.letter_labels.append(label)
        letters_row.addStretch(1)
        block_layout.addLayout(letters_row)

        self.create_buttons()
        self.create_mode_controls()

    def create_buttons(self):
        self.btn_new_game = QPushButton("Новая игра")
        self.btn_new_game.clicked.connect(self.start_new_game)
        self.btn_left = QPushButton("←")
        self.btn_right = QPushButton("→")
        self.btn_left.clicked.connect(self.go_back)
        self.btn_right.clicked.connect(self.go_forward)
        self.btn_hint = QPushButton("Подсказка")
        self.btn_hint.clicked.connect(self.show_hint)
        self.btn_computer = QPushButton("Ход компьютера")
        self.btn_computer.clicked.connect(self.computer_move)
        self.btn_menu = QPushButton("← В меню")
        self.btn_menu.setFixedSize(110, 36)
        self.btn_menu.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_menu.clicked.connect(self.return_to_menu)

        for button in (
            self.btn_new_game, self.btn_hint, self.btn_computer, self.btn_menu
        ):
            button.setObjectName("gameButton")
            button.setFixedHeight(40)
            button.setCursor(Qt.CursorShape.PointingHandCursor)

        for button in (self.btn_left, self.btn_right):
            button.setObjectName("navButton")
            button.setFixedSize(44, 40)
            button.setCursor(Qt.CursorShape.PointingHandCursor)

    def create_mode_controls(self):
        self.label_mode = QLabel("Режим")
        self.label_mode.setObjectName("fieldLabel")
        self.combo_mode = QComboBox()
        self.combo_mode.addItems(
            ["Вдвоём", "Я играю белыми", "Я играю чёрными"]
        )
        self.combo_mode.setFixedWidth(180)
        self.combo_mode.currentIndexChanged.connect(self.on_mode_changed)

        if self.HAS_LEVELS:
            self.label_level = QLabel("Уровень")
            self.label_level.setObjectName("fieldLabel")
            self.combo_level = QComboBox()
            self.combo_level.addItems([
                f"Лёгкий ({self.LEVEL_DEPTHS[0]})",
                f"Средний ({self.LEVEL_DEPTHS[1]})",
                f"Сложный ({self.LEVEL_DEPTHS[2]})",
                f"Максимум ({self.LEVEL_DEPTHS[3]})",
            ])
            self.combo_level.setFixedWidth(170)
            self.combo_level.setToolTip("Глубина просчёта компьютера")

        self.check_eval = QCheckBox("Показывать оценку")
        self.check_eval.setChecked(True)
        self.check_eval.toggled.connect(self.toggle_eval)

    def create_layouts(self):
        right_layout = QVBoxLayout(self.right_column)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(18)

        right_layout.addStretch(1)
        right_layout.addWidget(self.info_panel)
        right_layout.addWidget(self.last_move_panel)
        right_layout.addWidget(self.history_panel)
        right_layout.addWidget(self.saved_panel)
        right_layout.addStretch(1)

        nav_row = QHBoxLayout()
        nav_row.setSpacing(8)
        nav_row.addSpacing(24)
        nav_row.addStretch()
        nav_row.addWidget(self.btn_new_game)
        nav_row.addWidget(self.btn_left)
        nav_row.addWidget(self.btn_right)
        nav_row.addWidget(self.btn_hint)
        nav_row.addWidget(self.btn_computer)
        nav_row.addStretch()

        settings_row = QHBoxLayout()
        settings_row.setSpacing(8)
        settings_row.addSpacing(24)
        settings_row.addStretch()
        settings_row.addWidget(self.label_mode)
        settings_row.addWidget(self.combo_mode)

        if self.HAS_LEVELS:
            settings_row.addSpacing(16)
            settings_row.addWidget(self.label_level)
            settings_row.addWidget(self.combo_level)

        settings_row.addSpacing(16)
        settings_row.addWidget(self.check_eval)
        settings_row.addStretch()

        status_row = QHBoxLayout()
        status_row.setContentsMargins(0, 0, 0, 0)
        status_row.addSpacing(24)
        status_row.addStretch()
        status_row.addWidget(self.status_label)
        status_row.addStretch()

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(12)

        grid.addLayout(status_row, 0, 1)

        grid.addWidget(
            self.eval_column, 1, 0,
            alignment=Qt.AlignmentFlag.AlignTop
        )
        grid.addWidget(
            self.board_block,
            1, 1,
            alignment=(
                Qt.AlignmentFlag.AlignHCenter
                | Qt.AlignmentFlag.AlignTop
            )
        )
        grid.addWidget(
            self.right_column, 1, 2,
            alignment=Qt.AlignmentFlag.AlignTop
        )

        grid.addLayout(nav_row, 2, 1)
        grid.addLayout(settings_row, 3, 1)

        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.addWidget(self.btn_menu)
        top_bar.addStretch()

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(20, 20, 20, 20)
        outer_layout.addLayout(top_bar)
        outer_layout.addLayout(grid)
        outer_layout.addStretch(1)

    def create_board(self, host):
        raise NotImplementedError

    def new_game_state(self):
        raise NotImplementedError

    def clone_state(self):
        return copy.deepcopy(self.game)

    def clone_state_value(self, state):
        return copy.deepcopy(state)

    def state_to_data(self, state):
        return copy.deepcopy(state)

    def state_from_data(self, data):
        return copy.deepcopy(data)

    def current_player(self):
        raise NotImplementedError

    def get_result(self):
        raise NotImplementedError

    def render_pieces(self):
        raise NotImplementedError

    def evaluate_position(self):
        raise NotImplementedError

    def clear_selection(self):
        raise NotImplementedError

    def set_board_enabled(self, enabled):
        raise NotImplementedError

    def find_hint_move(self):
        raise NotImplementedError

    def highlight_hint(self, move):
        raise NotImplementedError

    def move_text(self, move):
        raise NotImplementedError

    def apply_move(self, move):
        raise NotImplementedError

    def find_computer_move(self):
        return self.find_hint_move()

    def coordinate_numbers(self):
        return [str(number) for number in range(self.BOARD_ROWS, 0, -1)]

    def coordinate_letters(self):
        return "abcdefgh"[:self.BOARD_COLS]

    def update_coordinates(self):
        numbers = self.coordinate_numbers()
        letters = self.coordinate_letters()

        for label, text in zip(self.number_labels, numbers):
            label.setText(text)
        for label, text in zip(self.letter_labels, letters):
            label.setText(text)

    def selected_human_side(self):
        index = self.combo_mode.currentIndex()
        if index == 1:
            return 1
        if index == 2:
            return -1
        return None

    def level_depth(self):
        if not self.HAS_LEVELS:
            return 0
        return self.LEVEL_DEPTHS[self.combo_level.currentIndex()]

    def turn_text(self):
        return "Ход белых" if self.current_player() > 0 else "Ход чёрных"

    def start_status_text(self):
        return "Ход белых · расстановка"

    def hint_text(self, move):
        return f"Подсказка: {self.move_text(move)}"

    def has_pending_continuation(self):
        return False

    def on_continuation_ready(self):
        return

    def update_eval(self):
        value = max(-1.0, min(1.0, self.evaluate_position()))
        self.eval_bar.set_value(value)

        if abs(value) < 0.005:
            self.eval_value.setText("0.00")
        else:
            self.eval_value.setText(f"{value:+.2f}")

    def update_eval_perspective(self):
        light_text = self.theme["light_text"]
        dark_text = self.theme["dark_text"]

        if self.human_side == -1:
            self.eval_bar.set_player(-1)
            self.mark_top.setText("+1")
            self.mark_top.setStyleSheet(f"color: {light_text};")
            self.mark_bottom.setText("−1")
            self.mark_bottom.setStyleSheet(f"color: {dark_text};")
        else:
            self.eval_bar.set_player(1)
            self.mark_top.setText("−1")
            self.mark_top.setStyleSheet(f"color: {dark_text};")
            self.mark_bottom.setText("+1")
            self.mark_bottom.setStyleSheet(f"color: {light_text};")

    def toggle_eval(self, checked):
        self.eval_bar.setVisible(checked)
        self.eval_value.setVisible(checked)
        self.mark_top.setVisible(checked)
        self.mark_zero.setVisible(checked)
        self.mark_bottom.setVisible(checked)

    def on_mode_changed(self):
        self.start_new_game()

    def refresh_controls(self):
        game_over = self.get_result() is not None
        browsing = self.history_index < len(self.state_history) - 1

        if self.human_side is None:
            human_turn = True
            computer_allowed = True
        else:
            human_turn = self.current_player() == self.human_side
            computer_allowed = False

        self.btn_hint.setEnabled(human_turn and not game_over and not browsing)
        self.btn_computer.setEnabled(
            computer_allowed and not game_over and not browsing
        )

    def maybe_start_computer(self):
        if self.human_side is None:
            return
        if self.get_result() is not None:
            return
        if self.has_pending_continuation():
            return
        if self.current_player() == self.human_side:
            return

        self.status_label.setText("Ход компьютера…")
        self.computer_timer.start(800)

    def start_new_game(self):
        self.computer_timer.stop()
        self.game = self.new_game_state()
        self.human_side = self.selected_human_side()
        self.result_recorded = False
        self.db_moves = []
        self.db_game_id = None
        self.db_started_at = now_iso()
        self.update_coordinates()
        self.update_eval_perspective()
        self.clear_selection()
        self.render_pieces()

        self.history_list.clear()
        self.last_move_label.setText("—")
        self.status_label.setText(self.start_status_text())

        self.set_board_enabled(True)

        self.state_history = [self.clone_state()]
        self.history_index = 0

        self.update_saved_count()
        self.refresh_controls()
        self.maybe_start_computer()

    def current_mode_code(self):
        index = self.combo_mode.currentIndex()
        if index == 0:
            return "pvp"
        if self.HAS_LEVELS:
            level = self.combo_level.currentIndex()
            return "ai_easy" if level < 2 else "ai_hard"
        return "human_white" if index == 1 else "human_black"

    def opponent_name(self):
        if self.selected_human_side() is None:
            return "Игрок 2"
        return "Компьютер"

    def result_code(self, result):
        if result is None:
            return None
        if result == 0:
            return "draw"
        if self.human_side is None:
            return "win" if result > 0 else "loss"
        return "win" if result == self.human_side else "loss"

    def elapsed_seconds(self):
        return seconds_between(self.db_started_at)

    def build_snapshot(self):
        data = {
            "app": "kustar",
            "version": 1,
            "game": self.GAME_KEY,
            "mode_index": self.combo_mode.currentIndex(),
            "human_side": self.human_side,
            "history_index": self.history_index,
            "states": [
                self.state_to_data(state) for state in self.state_history
            ],
            "moves": [
                self.history_list.item(index).text()
                for index in range(self.history_list.count())
            ],
            "last_move": self.last_move_label.text(),
            "db_moves": self.db_moves,
            "started_at": self.db_started_at,
            "saved_at": now_iso(),
        }
        if self.HAS_LEVELS:
            data["level_index"] = self.combo_level.currentIndex()
        return data

    def update_db_game(self, result=None):
        snapshot = self.build_snapshot()
        self.db_game_id = self.store.save_session(
            self.user_name,
            self.GAME_KEY,
            snapshot=snapshot,
            moves=self.db_moves,
            mode_code=self.current_mode_code(),
            opponent_name=self.opponent_name(),
            result=result,
            session_id=self.db_game_id,
            started_at=self.db_started_at,
            duration_seconds=self.elapsed_seconds() if result else None,
        )
        return self.db_game_id

    def check_game_over(self):
        result = self.get_result()

        if result is None:
            return None

        if result == 1:
            self.status_label.setText("Победа белых! 🎉")
        elif result == -1:
            self.status_label.setText("Победа чёрных! 🎉")
        elif result == 0:
            self.status_label.setText("Ничья!")

        if not self.result_recorded:
            self.result_recorded = True
            try:
                self.update_db_game(self.result_code(result))
                self.update_saved_count()
            except Exception:
                self.status_label.setText(
                    self.status_label.text() + " · не удалось записать в базу"
                )

        self.set_board_enabled(False)
        self.refresh_controls()
        return result

    def show_hint(self):
        if self.history_index < len(self.state_history) - 1:
            return
        if self.get_result() is not None:
            return
        if self.human_side is not None and self.current_player() != self.human_side:
            return

        move = self.find_hint_move()
        if move is None:
            return

        self.highlight_hint(move)
        self.status_label.setText(self.hint_text(move))

    def computer_move(self):
        if self.history_index < len(self.state_history) - 1:
            return
        if self.get_result() is not None:
            return
        if self.human_side is not None and self.current_player() == self.human_side:
            return

        move = self.find_computer_move()
        if move is None:
            return

        self.apply_move(move)

    def push_move_text(self, text):
        self.last_move_label.setText(text)
        self.history_list.addItem(
            f"{self.history_list.count() + 1}. {text}"
        )
        self.history_list.scrollToBottom()

    def record_state(self):
        self.state_history = self.state_history[:self.history_index + 1]
        self.state_history.append(self.clone_state())
        self.history_index += 1
        self.sync_history_selection()
        self.refresh_controls()

    def sync_history_selection(self):
        if self.history_index == 0:
            self.history_list.setCurrentRow(-1)
            return

        row = min(self.history_index - 1, self.history_list.count() - 1)
        if row < 0:
            return

        self.history_list.setCurrentRow(row)
        item = self.history_list.item(row)
        if item is not None:
            self.history_list.scrollToItem(item)

    def go_back(self):
        if self.history_index > 0:
            self.computer_timer.stop()
            self.history_index -= 1
            self.game = self.clone_state_value(
                self.state_history[self.history_index]
            )
            self.render_pieces()
            self.clear_selection()
            self.status_label.setText(
                f"Просмотр истории: {self.history_index} ход(ов)"
            )
            self.sync_history_selection()
            self.refresh_controls()

    def go_forward(self):
        if self.history_index < len(self.state_history) - 1:
            self.history_index += 1
            self.game = self.clone_state_value(
                self.state_history[self.history_index]
            )
            self.render_pieces()
            self.clear_selection()

            if self.history_index == len(self.state_history) - 1:
                self.status_label.setText(self.turn_text())
                self.on_latest_state()
            else:
                self.status_label.setText(
                    f"Просмотр истории: {self.history_index} ход(ов)"
                )

            self.sync_history_selection()
            self.refresh_controls()

    def on_latest_state(self):
        if self.has_pending_continuation():
            self.on_continuation_ready()
        else:
            self.maybe_start_computer()

    def update_saved_count(self):
        try:
            count = self.store.count_saved(self.user_name, self.GAME_KEY)
        except Exception:
            count = 0
        self.saved_label.setText(f"Сохранённые партии: {count}")

    def save_game(self):
        try:
            result = self.get_result()
            self.update_db_game(
                self.result_code(result) if result is not None else None
            )
        except Exception as error:
            self.status_label.setText(f"Не удалось сохранить: {error}")
            return

        self.update_saved_count()
        self.status_label.setText("Партия сохранена в базе")

    def load_game(self):
        try:
            entry = self.store.latest_saved(self.user_name, self.GAME_KEY)
        except Exception as error:
            self.status_label.setText(f"Не удалось прочитать базу: {error}")
            return

        if entry is None:
            self.status_label.setText("Нет сохранённых партий")
            return

        data = entry["snapshot"]
        states = data.get("states") or []
        if not states:
            self.status_label.setText("Сохранённая партия повреждена")
            return

        self.computer_timer.stop()

        self.state_history = [
            self.state_from_data(state) for state in states
        ]
        history_index = int(data.get("history_index", 0))
        self.history_index = max(0, min(history_index, len(self.state_history) - 1))
        self.game = self.clone_state_value(
            self.state_history[self.history_index]
        )

        self.combo_mode.blockSignals(True)
        self.combo_mode.setCurrentIndex(data.get("mode_index", 0))
        self.combo_mode.blockSignals(False)

        if self.HAS_LEVELS:
            self.combo_level.blockSignals(True)
            self.combo_level.setCurrentIndex(data.get("level_index", 0))
            self.combo_level.blockSignals(False)

        self.human_side = self.selected_human_side()
        self.db_moves = list(data.get("db_moves", []))
        self.db_game_id = entry["id"]
        self.db_started_at = data.get("started_at") or entry.get("started_at")
        self.result_recorded = self.get_result() is not None
        self.update_coordinates()
        self.update_eval_perspective()
        self.clear_selection()
        self.render_pieces()

        self.history_list.clear()
        for text in data.get("moves", []):
            self.history_list.addItem(text)

        self.last_move_label.setText(data.get("last_move", "—"))
        self.status_label.setText("Партия загружена из базы")
        self.set_board_enabled(self.get_result() is None)
        self.update_saved_count()
        self.sync_history_selection()
        self.refresh_controls()

        if self.history_index < len(self.state_history) - 1:
            self.status_label.setText(
                f"Просмотр истории: {self.history_index} ход(ов)"
            )
        elif self.get_result() is not None:
            self.check_game_over()
        elif self.has_pending_continuation():
            if (
                self.human_side is not None
                and self.current_player() != self.human_side
            ):
                self.computer_timer.start(700)
            else:
                self.on_continuation_ready()
        else:
            self.maybe_start_computer()

    def clear_saved_games(self):
        try:
            count = self.store.count_saved(self.user_name, self.GAME_KEY)
        except Exception:
            count = 0
        if not count:
            return

        answer = QMessageBox.question(
            self,
            "Очистить партии",
            "Удалить все сохранённые партии?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            self.store.clear_saved(self.user_name, self.GAME_KEY)
        except Exception as error:
            self.status_label.setText(f"Не удалось очистить: {error}")
            return

        self.update_saved_count()
        self.status_label.setText("Сохранённые партии очищены")

    def return_to_menu(self):
        self.close()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(event)

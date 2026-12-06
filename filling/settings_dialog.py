import sqlite3

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QCheckBox, QPushButton,
    QButtonGroup, QFrame, QMessageBox, QLayout, QApplication
)
from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import (
    QIcon, QPixmap, QPainter, QColor, QPen, QDesktopServices
)

import games_vvs.database.db as db
import games_vvs.database.storage as storage
from games_vvs.filling.app_settings import move_hints_enabled, store_move_hints
from games_vvs.style.theme import THEMES, get_theme_key, set_theme_key

CHECKERS = storage.CHECKERS
MILL = storage.MILL

DATABASES = (
    (CHECKERS, "checkers", "Шашки"),
    (MILL, "morris", "Мельница"),
)


class SettingsDialog(QDialog):
    def __init__(self, parent=None, store=None, user_name=None):
        super().__init__(parent)

        self.store = store
        self.user_name = user_name

        self.setObjectName("settingsDialog")
        self.setWindowTitle("Настройки")
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.theme_buttons = {}

        self.create_widgets()
        self.create_layout()
        self.update_db_status()

        self.ensurePolished()
        app = QApplication.instance()
        sheet = app.styleSheet() if app is not None else ""
        self.setStyleSheet(sheet or " ")
        self.ensurePolished()
        self.layout().invalidate()
        self.layout().setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)

    def create_widgets(self):
        self.title_label = QLabel("Настройки")
        self.title_label.setObjectName("dialogTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.hint_label = QLabel("Настрой игру под себя")
        self.hint_label.setObjectName("dialogHint")
        self.hint_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.theme_group = QButtonGroup(self)
        self.theme_group.setExclusive(True)

        current_key = get_theme_key()
        for key, theme in THEMES.items():
            button = QPushButton(theme["name"])
            button.setObjectName("themeButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setFixedHeight(46)
            button.setIcon(self.make_swatch(theme))
            button.setIconSize(QPixmap(48, 24).size())
            button.setChecked(key == current_key)
            self.theme_group.addButton(button)
            self.theme_buttons[key] = button

        self.interface_title = QLabel("ИНТЕРФЕЙС")
        self.interface_title.setObjectName("sectionTitle")

        self.hints_check = self.make_checkbox(
            "Подсветка доступных ходов", move_hints_enabled()
        )
        self.hints_check.setToolTip(
            "Показывать точки и кружки на клетках, куда можно сходить"
        )

        self.data_title = QLabel("ДАННЫЕ")
        self.data_title.setObjectName("sectionTitle")

        self.db_panel = QFrame()
        self.db_panel.setObjectName("dbPanel")
        self.db_panel.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        db_layout = QVBoxLayout(self.db_panel)
        db_layout.setContentsMargins(14, 12, 14, 12)
        db_layout.setSpacing(4)

        self.db_status_label = QLabel()
        self.db_status_label.setObjectName("dbStatus")

        self.db_details_label = QLabel()
        self.db_details_label.setObjectName("dbDetails")
        self.db_details_label.setWordWrap(True)
        self.db_details_label.setFixedWidth(428)

        db_layout.addWidget(self.db_status_label)
        db_layout.addWidget(self.db_details_label)

        self.db_open_button = QPushButton("Открыть папку")
        self.db_check_button = QPushButton("Проверить")
        self.db_clear_button = QPushButton("Очистить сохранения")

        self.db_open_button.setToolTip("Открыть папку с базами SQLite")
        self.db_check_button.setToolTip("Проверить целостность баз SQLite")
        self.db_clear_button.setToolTip(
            "Удалить незавершённые сохранения текущего игрока"
        )

        for button, handler in (
            (self.db_open_button, self.open_data_folder),
            (self.db_check_button, self.check_databases),
            (self.db_clear_button, self.clear_saved_games),
        ):
            button.setObjectName("secondaryButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            button.setFixedHeight(36)
            button.clicked.connect(handler)

        self.done_button = QPushButton("Готово")
        self.done_button.setObjectName("primaryButton")
        self.done_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.done_button.clicked.connect(self.save_and_close)

    def make_swatch(self, theme):
        pixmap = QPixmap(48, 24)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        painter.setBrush(QColor(theme["light"]))
        painter.setPen(QPen(QColor(theme["light_rim"]), 2))
        painter.drawEllipse(2, 3, 18, 18)

        painter.setBrush(QColor(theme["dark"]))
        painter.setPen(QPen(QColor(theme["dark_rim"]), 2))
        painter.drawEllipse(26, 3, 18, 18)

        painter.end()
        return QIcon(pixmap)

    def make_checkbox(self, text, checked):
        checkbox = QCheckBox(text)
        checkbox.setChecked(checked)
        checkbox.setCursor(Qt.CursorShape.PointingHandCursor)
        return checkbox

    def create_layout(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(8)

        layout.addWidget(self.title_label)
        layout.addWidget(self.hint_label)
        layout.addSpacing(6)
        layout.addWidget(self.interface_title)

        for button in self.theme_buttons.values():
            layout.addWidget(button)

        layout.addWidget(self.hints_check)

        layout.addSpacing(6)
        layout.addWidget(self.data_title)
        layout.addWidget(self.db_panel)

        db_buttons = QHBoxLayout()
        db_buttons.setSpacing(8)
        db_buttons.addWidget(self.db_open_button)
        db_buttons.addWidget(self.db_check_button)
        db_buttons.addStretch()
        db_buttons.addWidget(self.db_clear_button)
        layout.addLayout(db_buttons)

        layout.addStretch()
        layout.addSpacing(8)
        layout.addWidget(self.done_button)

        self.setLayout(layout)

    def selected_theme(self):
        for key, button in self.theme_buttons.items():
            if button.isChecked():
                return key
        return get_theme_key()

    def count_saved(self, game):
        if self.store is not None:
            return self.store.count_saved(self.user_name, game)
        return storage.count_saved(game, self.user_name)

    def clear_saved(self, game):
        if self.store is not None:
            return self.store.clear_saved(self.user_name, game)
        return storage.clear_saved(game, self.user_name)

    def update_db_status(self):
        paths = [db.db_path_for(db_game) for _, db_game, _ in DATABASES]
        missing = [path for path in paths if not path.exists()]

        if missing:
            self.db_status_label.setText(
                '<span style="color:#c0392b;">●</span> '
                "Базы SQLite не найдены"
            )
        else:
            self.db_status_label.setText(
                '<span style="color:#7b975e;">●</span> '
                "Базы SQLite подключены"
            )

        counts = []
        for game, _, title in DATABASES:
            try:
                value = self.count_saved(game)
            except Exception:
                value = "—"
            counts.append(f"{title}: {value}")

        player = self.user_name or "гость"
        file_names = " · ".join(path.name for path in paths)
        self.db_details_label.setText(
            f"Игрок: {player} · файлы: {file_names}\n"
            "Незавершённые партии: " + " · ".join(counts)
        )

        tooltip = "\n".join(str(path) for path in paths)
        self.db_status_label.setToolTip(tooltip)
        self.db_details_label.setToolTip(tooltip)

    def open_data_folder(self):
        folder = db.db_path_for(DATABASES[0][1]).parent
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def check_databases(self):
        problems = []

        for _, db_game, title in DATABASES:
            path = db.db_path_for(db_game)
            if not path.exists():
                problems.append(f"{title}: файл не найден — {path}")
                continue
            try:
                conn = db.connect(path)
                try:
                    row = conn.execute("PRAGMA integrity_check").fetchone()
                finally:
                    conn.close()
                result = str(row[0]) if row else "нет результата"
                if result.lower() != "ok":
                    problems.append(f"{title}: {result}")
            except sqlite3.Error as exc:
                problems.append(f"{title}: {exc}")

        self.update_db_status()

        if problems:
            QMessageBox.warning(
                self, "Проверка баз", "\n".join(problems)
            )
        else:
            QMessageBox.information(
                self, "Проверка баз", "Обе базы SQLite исправны."
            )

    def clear_saved_games(self):
        answer = QMessageBox.question(
            self,
            "Очистить сохранения",
            "Удалить все незавершённые сохранённые партии "
            "текущего игрока?\nЗавершённые партии и статистика останутся.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        total = 0
        errors = []

        for game, _, title in DATABASES:
            try:
                total += self.clear_saved(game)
            except Exception as exc:
                errors.append(f"{title}: {exc}")

        self.update_db_status()

        if errors:
            QMessageBox.warning(self, "Ошибка базы", "\n".join(errors))
        elif total:
            QMessageBox.information(
                self, "Сохранения", f"Удалено партий: {total}."
            )
        else:
            QMessageBox.information(
                self, "Сохранения", "Незавершённых сохранений нет."
            )

    def save_and_close(self):
        store_move_hints(self.hints_check.isChecked())
        set_theme_key(self.selected_theme())
        self.accept()

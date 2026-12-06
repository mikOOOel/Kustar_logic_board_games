from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QToolButton, QPushButton, QApplication, QDialog, QPushButton, QMessageBox
)
from PyQt6.QtCore import (
    Qt, QSize, QPoint, QPropertyAnimation, pyqtSignal
)
from PyQt6.QtGui import QIcon
from PyQt6.QtSvgWidgets import QSvgWidget

from games_vvs.filling.accounts import CHECKERS, MILL
from games_vvs.filling.auth_dialog import AuthDialog
from games_vvs.windows.checkers_window import CheckersWindow
from games_vvs.windows.mill_window import MillWindow
from games_vvs.filling.rules import RULES
from games_vvs.filling.rules_dialog import RulesDialog
from games_vvs.filling.settings_dialog import SettingsDialog


class GameCard(QPushButton):
    
    rules_clicked = pyqtSignal()

    def __init__(self, title, filename, parent=None):
        super().__init__(parent)

        self.setObjectName("gameCard")
        self.setFixedSize(420, 480)

        self.preview = QSvgWidget("assets/" + filename)
        self.preview.setFixedSize(360, 360)
        self.preview.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.title_label = QLabel(title.upper())
        self.title_label.setObjectName("gameTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self.rules_button = QPushButton("Правила игры")
        self.rules_button.setObjectName("rulesButton")

        layout = QVBoxLayout()
        layout.setContentsMargins(24, 20, 24, 16)
        layout.setSpacing(4)
        layout.addStretch()
        layout.addWidget(self.preview, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title_label)
        layout.addWidget(self.rules_button, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addStretch()
        self.setLayout(layout)

        self.rules_button.clicked.connect(self.rules_clicked.emit)


class BouncingLogo(QSvgWidget):
    def __init__(self, path, parent=None):
        super().__init__(path, parent)

        self.base_pos = QPoint()
        self.animation = QPropertyAnimation(self, b"pos", self)
        self.animation.setDuration(900)

    def enterEvent(self, event):
        self.base_pos = self.pos()
        self.animation.stop()

        base = self.base_pos
        self.animation.setKeyValueAt(0.0, base)
        self.animation.setKeyValueAt(0.15, base - QPoint(0, 8))
        self.animation.setKeyValueAt(0.3, base)
        self.animation.setKeyValueAt(0.45, base - QPoint(0, 6))
        self.animation.setKeyValueAt(0.6, base)
        self.animation.setKeyValueAt(0.75, base - QPoint(0, 4))
        self.animation.setKeyValueAt(1.0, base)
        self.animation.start()

        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.animation.state() == QPropertyAnimation.State.Running:
            self.animation.stop()
            self.move(self.base_pos)
        super().leaveEvent(event)


class MainWindow(QMainWindow):
    def __init__(self, store):
        super().__init__()

        self.store = store
        self.user_name = None
        self.game_window = None

        self.setWindowTitle("KUSTAR")
        self.setObjectName("mainWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumSize(1060, 760)

        self.create_widgets() 
        self.create_layouts()
        self.update_header()

    def create_widgets(self):
        self.central_widget = QWidget()
        self.central_widget.setObjectName("centralWidget")
        self.central_widget.setAttribute(
            Qt.WidgetAttribute.WA_StyledBackground, True
        )

        self.header = QWidget()
        self.header.setObjectName("header")
        self.header.setFixedHeight(64)

        self.content = QWidget()
        self.content.setObjectName("content")

        self.footer = QWidget()
        self.footer.setObjectName("footer")
        self.footer.setFixedHeight(104)

        self.profile_name = QLabel("Гость")
        self.profile_name.setObjectName("profileName")

        self.profile_stats = QLabel("")
        self.profile_stats.setObjectName("profileStats")

        self.account_button = QPushButton("Войти")
        self.account_button.setObjectName("accountButton")
        self.account_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.account_button.clicked.connect(self.toggle_account)

        self.settings_button = QToolButton()
        self.settings_button.setObjectName("settingsButton")
        self.settings_button.setIcon(QIcon("assets/settings.svg"))
        self.settings_button.setIconSize(QSize(24, 24))
        self.settings_button.setFixedSize(44, 44)
        self.settings_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.settings_button.setToolTip("Настройки")
        self.settings_button.clicked.connect(self.open_settings)

        self.checkers = self.create_game_card("Шашки", "checkers.svg", "checkers")
        self.mill = self.create_game_card("Мельница", "mill.svg", "mill")

        self.footer_logo = BouncingLogo("assets/logo.svg")
        self.footer_logo.setFixedSize(200, 60)

    def create_game_card(self, title, filename, rules_key):
        card = GameCard(title, filename)

        card.clicked.connect(lambda: self.open_game(title))
        card.rules_clicked.connect(lambda: self.open_rules(rules_key))

        return card

    def create_layouts(self):
        profile_layout = QVBoxLayout()
        profile_layout.setContentsMargins(0, 0, 0, 0)
        profile_layout.setSpacing(2)
        profile_layout.addWidget(self.profile_name)
        profile_layout.addWidget(self.profile_stats)

        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)
        header_layout.addLayout(profile_layout)
        header_layout.addStretch()
        header_layout.addWidget(self.account_button)
        header_layout.addWidget(self.settings_button)
        self.header.setLayout(header_layout)

        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(32)
        content_layout.addStretch()
        content_layout.addWidget(self.checkers, alignment=Qt.AlignmentFlag.AlignCenter)
        content_layout.addWidget(self.mill, alignment=Qt.AlignmentFlag.AlignCenter)
        content_layout.addStretch()
        self.content.setLayout(content_layout)

        footer_layout = QHBoxLayout()
        footer_layout.setContentsMargins(0, 0, 0, 0)
        footer_layout.addStretch()
        footer_layout.addWidget(self.footer_logo)
        footer_layout.addStretch()
        self.footer.setLayout(footer_layout)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(32, 24, 32, 24)
        main_layout.setSpacing(20)
        main_layout.addWidget(self.header)
        main_layout.addWidget(self.content, stretch=1)
        main_layout.addWidget(self.footer)

        self.central_widget.setLayout(main_layout)
        self.setCentralWidget(self.central_widget)

    def toggle_account(self):
        if self.user_name:
            self.set_user(None)
            return

        dialog = AuthDialog(self.store, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.set_user(dialog.user)

    def set_user(self, name):
        self.user_name = name
        self.update_header()

    def update_header(self):
        if self.user_name:
            try:
                checkers = self.store.stats(self.user_name, CHECKERS)
                mill = self.store.stats(self.user_name, MILL)
                self.profile_stats.setText(
                    f"Шашки: {checkers['wins']}/{checkers['games_total']}"
                    f"   ·   Мельница: {mill['wins']}/{mill['games_total']}"
                )
                self.profile_stats.setToolTip(
                    "Победы / завершённые партии по данным баз SQLite"
                )
            except Exception:
                self.profile_stats.setText("Статистика недоступна")
            self.profile_name.setText(self.user_name)
            self.account_button.setText("Выйти")
        else:
            self.profile_name.setText("Гость")
            self.profile_stats.setText("Войдите, чтобы сохранять результаты")
            self.profile_stats.setToolTip("")
            self.account_button.setText("Войти")
    
    def open_game(self, title):
        if title == "Шашки":
            window = CheckersWindow(self.store, self.user_name)
        elif title == "Мельница":
            window = MillWindow(self.store, self.user_name)
        else:
            QMessageBox.information(self, title, f"Игра «{title}» скоро появится")
            return

        self.game_window = window
        self.game_window.setAttribute(
            Qt.WidgetAttribute.WA_DeleteOnClose, True
        )
        self.game_window.destroyed.connect(
            lambda: self.show_main_again()
        )
        self.hide()
        self.game_window.showFullScreen()

    def show_main_again(self):
        self.game_window = None
        self.update_header()
        self.showFullScreen()

    def open_rules(self, key):
        title, text = RULES[key]
        RulesDialog(title, text, self).exec()

    def open_settings(self):
        SettingsDialog(self, self.store, self.user_name).exec()
        self.update_header()

    def closeEvent(self, event):
        QApplication.instance().quit()
        super().closeEvent(event)

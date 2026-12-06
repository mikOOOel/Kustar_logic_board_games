from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QTextBrowser, QPushButton
)
from PyQt6.QtCore import Qt


class RulesDialog(QDialog):
    def __init__(self, title, text, parent=None):
        super().__init__(parent)

        self.setObjectName("rulesDialog")
        self.setWindowTitle(title)
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumSize(520, 520)

        self.create_widgets(title, text)
        self.create_layout()

    def create_widgets(self, title, text):
        self.title_label = QLabel(title)
        self.title_label.setObjectName("dialogTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.text_view = QTextBrowser()
        self.text_view.setObjectName("rulesText")
        self.text_view.setPlainText(text)

        self.close_button = QPushButton("Понятно")
        self.close_button.setObjectName("primaryButton")
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self.accept)

    def create_layout(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)

        layout.addWidget(self.title_label)
        layout.addWidget(self.text_view, stretch=1)
        layout.addWidget(self.close_button)

        self.setLayout(layout)

from PyQt6.QtWidgets import (
    QWidget, QProgressBar, QVBoxLayout, QGraphicsOpacityEffect
)
from PyQt6.QtCore import (
    Qt, QPropertyAnimation, pyqtSignal
)
from PyQt6.QtSvgWidgets import QSvgWidget

class SplashScreen(QWidget):

    finished = pyqtSignal()

    def __init__(self):
        super().__init__()

        self.setObjectName("splash")

        self.create_widgets()
        self.create_layout()
        self.create_animations()

    def create_widgets(self):
        self.logo_view = QSvgWidget("assets/logo.svg")
        self.logo_view.setFixedSize(800, 240)
        self.logo_view.setObjectName("logo")

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(12)
        self.progress_bar.setObjectName("splashProgress")

    def create_layout(self):
        self.main_layout = QVBoxLayout()
        self.main_layout.addStretch()
        self.main_layout.addWidget(self.logo_view, alignment=Qt.AlignmentFlag.AlignCenter)
        self.main_layout.addStretch()
        self.main_layout.addWidget(self.progress_bar)
        self.main_layout.setContentsMargins(50, 50, 50, 80)
        self.setLayout(self.main_layout)

    def create_animations(self):
        self.logo_effect = QGraphicsOpacityEffect()
        self.logo_effect.setOpacity(0.0)
        self.logo_view.setGraphicsEffect(self.logo_effect)

        self.logo_animation = QPropertyAnimation(self.logo_effect, b"opacity")
        self.logo_animation.setDuration(800)
        self.logo_animation.setStartValue(0.0)
        self.logo_animation.setEndValue(1.0)

        self.progress_animation = QPropertyAnimation(self.progress_bar, b"value")
        self.progress_animation.setDuration(2000)
        self.progress_animation.setStartValue(0)
        self.progress_animation.setEndValue(100)
        self.progress_animation.finished.connect(self.finish)

    def start(self):
        self.logo_animation.start()
        self.progress_animation.start()

    def finish(self):
        self.finished.emit()

import glob
import os
import sys

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QFontDatabase, QPalette, QColor
from qasync import QEventLoop

from windows.splash_screen import SplashScreen
from windows.main_window import MainWindow
from filling.accounts import UserStore

STYLE_PATH = "style/style.qss"
FONTS_DIR = "assets/fonts"


class AppController:
    def __init__(self, app):
        self.app = app
        self.store = UserStore()
        self.window = None

        self.splash = SplashScreen()
        self.splash.finished.connect(self.open_main)
        self.splash.showFullScreen()
        QTimer.singleShot(250, self.splash.start)

    def open_main(self):
        self.window = MainWindow(self.store)
        self.window.showFullScreen()
        QTimer.singleShot(150, self.splash.close)


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    palette = app.palette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#f4f0e6"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#faf6ec"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#ece4d3"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#14213d"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#14213d"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#f4f0e6"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#14213d"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#9aa1ad"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#14213d"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#f4f0e6"))
    app.setPalette(palette)

    for font_path in glob.glob(os.path.join(FONTS_DIR, "*.ttf")):
        QFontDatabase.addApplicationFont(os.path.abspath(font_path))

    app.setStyleSheet(open(STYLE_PATH, encoding="utf-8").read())

    controller = AppController(app)
    with QEventLoop(app) as loop:
        return loop.run_forever()


if __name__ == "__main__":
    sys.exit(main())

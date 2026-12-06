from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QLabel, QLineEdit,
    QPushButton, QTabWidget, QWidget, QHBoxLayout
)
from PyQt6.QtCore import Qt
from PyQt6.QtSvgWidgets import QSvgWidget


class AuthDialog(QDialog):
    def __init__(self, store, parent=None):
        super().__init__(parent)

        self.store = store
        self.user = None

        self.setObjectName("authDialog")
        self.setWindowTitle("KUSTAR")
        self.setModal(True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

        self.create_widgets()
        self.create_layout()

    def create_widgets(self):
        self.logo = QSvgWidget("assets/logo.svg")
        self.logo.setFixedSize(240, 72)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("authTabs")
        self.tabs.addTab(self.create_login_tab(), "Вход")
        self.tabs.addTab(self.create_register_tab(), "Регистрация")

    def create_login_tab(self):
        tab = QWidget()

        self.login_name = QLineEdit()
        self.login_name.setPlaceholderText("Имя игрока")

        self.login_password = QLineEdit()
        self.login_password.setPlaceholderText("Пароль")
        self.login_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.login_password.returnPressed.connect(self.try_login)

        self.login_error = QLabel("")
        self.login_error.setObjectName("errorLabel")
        self.login_error.setWordWrap(True)
        self.login_error.setMinimumHeight(20)

        self.login_button = QPushButton("Войти")
        self.login_button.setObjectName("primaryButton")
        self.login_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.login_button.clicked.connect(self.try_login)

        layout = QVBoxLayout()
        layout.setContentsMargins(4, 20, 4, 8)
        layout.setSpacing(12)
        layout.addWidget(self.login_name)
        layout.addWidget(self.login_password)
        layout.addWidget(self.login_error)
        layout.addWidget(self.login_button)
        layout.addStretch()

        tab.setLayout(layout)
        return tab

    def create_register_tab(self):
        tab = QWidget()

        self.register_name = QLineEdit()
        self.register_name.setPlaceholderText("Имя игрока")

        self.register_password = QLineEdit()
        self.register_password.setPlaceholderText("Пароль (от 4 символов)")
        self.register_password.setEchoMode(QLineEdit.EchoMode.Password)

        self.register_repeat = QLineEdit()
        self.register_repeat.setPlaceholderText("Повторите пароль")
        self.register_repeat.setEchoMode(QLineEdit.EchoMode.Password)
        self.register_repeat.returnPressed.connect(self.try_register)

        self.register_error = QLabel("")
        self.register_error.setObjectName("errorLabel")
        self.register_error.setWordWrap(True)
        self.register_error.setMinimumHeight(20)

        self.register_button = QPushButton("Создать аккаунт")
        self.register_button.setObjectName("primaryButton")
        self.register_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.register_button.clicked.connect(self.try_register)

        layout = QVBoxLayout()
        layout.setContentsMargins(4, 20, 4, 8)
        layout.setSpacing(12)
        layout.addWidget(self.register_name)
        layout.addWidget(self.register_password)
        layout.addWidget(self.register_repeat)
        layout.addWidget(self.register_error)
        layout.addWidget(self.register_button)
        layout.addStretch()

        tab.setLayout(layout)
        return tab

    def create_layout(self):
        self.form_container = QWidget()
        self.form_container.setFixedWidth(450) 

        form_layout = QVBoxLayout(self.form_container)
        form_layout.setContentsMargins(0, 0, 0, 0)
        form_layout.setSpacing(18)
        form_layout.addWidget(self.logo, alignment=Qt.AlignmentFlag.AlignCenter)
        form_layout.addWidget(self.tabs)

        h_layout = QHBoxLayout()
        h_layout.addStretch()             
        h_layout.addWidget(self.form_container)
        h_layout.addStretch()            

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(32, 28, 32, 28)
        main_layout.addStretch()           
        main_layout.addLayout(h_layout)  
        main_layout.addStretch() 

        self.setLayout(main_layout)

    def try_login(self):
        name = self.login_name.text().strip()
        password = self.login_password.text()

        if not name or not password:
            self.login_error.setText("Введите имя и пароль.")
            return

        ok, message = self.store.login(name, password)
        if not ok:
            self.login_error.setText(message)
            return

        self.user = name
        self.accept()

    def try_register(self):
        name = self.register_name.text().strip()
        password = self.register_password.text()
        repeat = self.register_repeat.text()

        if not name or not password:
            self.register_error.setText("Заполните все поля.")
            return

        if len(password) < 4:
            self.register_error.setText("Пароль должен быть не короче 4 символов.")
            return

        if password != repeat:
            self.register_error.setText("Пароли не совпадают.")
            return

        ok, message = self.store.register(name, password)
        if not ok:
            self.register_error.setText(message)
            return

        self.user = name
        self.accept()

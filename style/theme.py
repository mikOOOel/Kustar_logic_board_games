from PyQt6.QtCore import QSettings

THEMES = {
    "classic": {
        "name": "Чёрно-белая",
        "light": "#ffffff",
        "light_rim": "#c9c3b8",
        "dark": "#0b0f1a",
        "dark_rim": "#f4f0e6",
        "bar_light": "#d8cfbd",
        "bar_dark": "#14213d",
        "light_text": "#7b8494",
        "dark_text": "#14213d",
    },
    "checkers": {
        "name": "Зелёно-коралловая",
        "light": "#9fb982",
        "light_rim": "#7b975e",
        "dark": "#e2725b",
        "dark_rim": "#b0523c",
        "bar_light": "#9fb982",
        "bar_dark": "#e2725b",
        "light_text": "#7b975e",
        "dark_text": "#b0523c",
    },
    "mill": {
        "name": "Жёлто-розовая",
        "light": "#ffd34d",
        "light_rim": "#e6ad2e",
        "dark": "#d76a8a",
        "dark_rim": "#b04e6c",
        "bar_light": "#ffd34d",
        "bar_dark": "#d76a8a",
        "light_text": "#9c7c17",
        "dark_text": "#b04e6c",
    },
}

DEFAULT_THEME = "classic"


def get_theme_key():
    settings = QSettings("KUSTAR", "Games")
    key = settings.value("theme", DEFAULT_THEME)
    return key if key in THEMES else DEFAULT_THEME


def set_theme_key(key):
    if key in THEMES:
        QSettings("KUSTAR", "Games").setValue("theme", key)


def current_theme():
    return THEMES[get_theme_key()]

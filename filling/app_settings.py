# Пользовательские настройки интерфейса, общие для меню и игр.

from PyQt6.QtCore import QSettings

ORGANIZATION = "KUSTAR"
APPLICATION = "Games"


def _settings():
    return QSettings(ORGANIZATION, APPLICATION)


def move_hints_enabled():
    return _settings().value("hints", True, type=bool)


def store_move_hints(enabled):
    settings = _settings()
    settings.setValue("hints", bool(enabled))
    settings.sync()

"""Połączenie z bazą SQLite.

Każde zapytanie HTTP dostaje jedno połączenie, trzymane w obiekcie `g`
(globalny „schowek” Flaska, ważny tylko podczas jednego zapytania).
Po zakończeniu zapytania połączenie jest zamykane.
"""
import os
import sqlite3
from datetime import datetime

from flask import g

# Ścieżkę ustawia docker-compose.yml (plik leży w wolumenie, więc przetrwa restart kontenera).
# Bez Dockera baza powstanie po prostu obok kodu.
DATABASE = os.environ.get("FLOWLY_DB", "flowly.db")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        # Dzięki temu wiersze zachowują się jak słowniki: row["title"] zamiast row[1]
        g.db.row_factory = sqlite3.Row
        # SQLite domyślnie NIE sprawdza kluczy obcych – trzeba to włączyć ręcznie
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def now():
    """Aktualny czas jako tekst, w formacie, w jakim trzymamy go w bazie."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

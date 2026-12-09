"""Tworzy pustą bazę i pierwsze konto administratora.

Uruchom raz (przy działającym docker compose):
    docker compose run --rm web python init_db.py

UWAGA: kasuje istniejące dane (patrz DROP TABLE w schema.sql), dlatego najpierw pyta o zgodę.
"""
import os
import sqlite3
from datetime import datetime
from getpass import getpass

from werkzeug.security import generate_password_hash

from db import DATABASE

if os.path.exists(DATABASE):
    answer = input(f"Baza {DATABASE} już istnieje. Usunąć wszystkie dane i zacząć od nowa? (t/n): ")
    if answer.strip().lower() != "t":
        print("Przerwano, nic nie zmieniono.")
        raise SystemExit

conn = sqlite3.connect(DATABASE)
with open("schema.sql", encoding="utf-8") as f:
    conn.executescript(f.read())

print("Tworzenie konta administratora")
username = input("Login: ").strip()
full_name = input("Imię i nazwisko: ").strip()
password = getpass("Hasło (nie będzie widoczne): ")

if not username or not full_name or len(password) < 8:
    print("Login i imię nie mogą być puste, a hasło musi mieć co najmniej 8 znaków.")
    raise SystemExit(1)

conn.execute(
    "INSERT INTO users (username, password_hash, full_name, role, created_at) VALUES (?, ?, ?, 'admin', ?)",
    (username, generate_password_hash(password), full_name, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
)
conn.commit()
conn.close()
print(f"Gotowe. Możesz się zalogować jako {username}.")

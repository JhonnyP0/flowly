"""Przygotowuje (albo resetuje) dane demo: konta szefa i pracowników oraz przykładowe zadania.

Uruchomienie:
    docker compose run --rm web python seed_demo.py

UWAGA: skrypt usuwa WSZYSTKIE zadania i WSZYSTKIE konta poza administratorem,
a potem tworzy dane demo od nowa. Konto administratora zostaje bez zmian.
Służy do instancji demonstracyjnej – można go uruchamiać codziennie z crona.
"""
import secrets
import sqlite3
from datetime import datetime, timedelta

from werkzeug.security import generate_password_hash

from db import DATABASE

DEMO_PASSWORD = "demo1234"   # hasło do publicznych kont demo – podane w README

POSITIONS = ["IT", "HR", "Finanse", "Zarząd"]

# login, imię i nazwisko, rola, stanowisko, czy hasło jest publiczne
USERS = [
    ("szef-demo", "Anna Nowak", "boss", "Zarząd", True),
    ("pracownik-demo", "Piotr Wiśniewski", "employee", "IT", True),
    ("k.zielinska", "Katarzyna Zielińska", "employee", "HR", False),
    ("t.lewandowski", "Tomasz Lewandowski", "employee", "Finanse", False),
]

NOW = datetime.now()


def ago(hours):
    """Czas sprzed podanej liczby godzin, w formacie z bazy. Ujemna liczba = w przyszłości."""
    return (NOW - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")


# tytuł, opis, status, kto wykonuje (login albo None = kolejka),
# utworzone (h temu), rozpoczęte (h temu), zakończone (h temu), termin (h temu), opis problemu
TASKS = [
    ("Konfiguracja VPN dla nowych pracowników", "Konta VPN dla trzech osób z działu sprzedaży.",
     "in_progress", "pracownik-demo", 26, 20, None, -24, None),
    ("Migracja skrzynek pocztowych", "Przeniesienie skrzynek działu HR na nowy serwer.",
     "problem", "pracownik-demo", 50, 30, None, -48,
     "Brak dostępu do starego serwera poczty – czekam na dane od dostawcy."),
    ("Instrukcja logowania do nowego systemu", "Krótka instrukcja PDF dla wszystkich pracowników.",
     "todo", "pracownik-demo", 3, None, None, -72, None),
    ("Reset haseł po audycie", "Wymuszenie zmiany haseł na kontach wskazanych w raporcie z audytu.",
     "done", "pracownik-demo", 75, 72, 52, None, None),
    ("Aktualizacja polityki haseł", "Nowe wymagania: min. 12 znaków i MFA dla kont administracyjnych.",
     "done", "k.zielinska", 96, 90, 60, None, None),
    ("Przegląd umów z dostawcami", "Sprawdzenie terminów wypowiedzenia umów na 2027 rok.",
     "todo", "k.zielinska", 100, None, None, 20, None),
    ("Raport kosztów za listopad", "Zestawienie kosztów działów w podziale na projekty.",
     "in_progress", "t.lewandowski", 30, 6, None, -30, None),
    ("Wymiana tonera w drukarce na 2. piętrze", "", "queue", None, 2, None, None, None, None),
    ("Inwentaryzacja laptopów", "Spisanie numerów seryjnych i przypisanie sprzętu do osób.",
     "queue", None, 28, None, None, -120, None),
    ("Onboarding nowej osoby w księgowości", "Konto, sprzęt, dostęp do systemu finansowego.",
     "queue", None, 7, None, None, -48, None),
]

conn = sqlite3.connect(DATABASE)
conn.execute("PRAGMA foreign_keys = ON")

# 1. Czyścimy dane demo (zadania najpierw – odwołują się do użytkowników)
conn.execute("DELETE FROM tasks")
conn.execute("DELETE FROM users WHERE role != 'admin'")

# 2. Stanowiska – dodajemy tylko te, których jeszcze nie ma
for name in POSITIONS:
    conn.execute("INSERT OR IGNORE INTO positions (name) VALUES (?)", (name,))
position_id = {row[1]: row[0] for row in conn.execute("SELECT id, name FROM positions")}

# 3. Konta. Publiczne dostają hasło demo, pozostałe – losowe, którego nikt nie zna
user_id = {}
for username, full_name, role, position, public in USERS:
    password = DEMO_PASSWORD if public else secrets.token_urlsafe(16)
    cursor = conn.execute(
        "INSERT INTO users (username, password_hash, full_name, role, position_id, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (username, generate_password_hash(password), full_name, role, position_id[position], ago(24 * 30)),
    )
    user_id[username] = cursor.lastrowid

# 4. Zadania – wszystkie „dodane” przez szefa demo
for title, description, status, owner, created, started, finished, due, note in TASKS:
    conn.execute(
        "INSERT INTO tasks (title, description, status, problem_note, created_by, assigned_to,"
        " created_at, started_at, finished_at, due_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (title, description, status, note, user_id["szef-demo"],
         user_id[owner] if owner else None,
         ago(created),
         ago(started) if started is not None else None,
         ago(finished) if finished is not None else None,
         ago(due) if due is not None else None),
    )

conn.commit()
conn.close()
print(f"Dane demo gotowe ({NOW:%Y-%m-%d %H:%M}). Konta: szef-demo / pracownik-demo, hasło: {DEMO_PASSWORD}")

-- Struktura bazy danych Flowly.
-- Uruchamiana raz przez init_db.py. DROP na początku = czysta baza przy każdym uruchomieniu.

DROP TABLE IF EXISTS tasks;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS positions;

-- Stanowiska (HR, Finanse, IT...). Dodaje je tylko admin.
CREATE TABLE positions (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

-- Użytkownicy. Rola decyduje, który panel widzi:
--   admin    – konfiguruje stanowiska i konta
--   boss     – szef: dodaje pracowników i zadania
--   employee – pracownik: wykonuje zadania
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,          -- nigdy nie trzymamy hasła wprost, tylko jego hash
    full_name     TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('admin', 'boss', 'employee')),
    position_id   INTEGER REFERENCES positions(id),   -- może być puste (np. u admina)
    created_at    TEXT NOT NULL
);

-- Zadania.
-- status:
--   queue        – w kolejce, nikt go jeszcze nie wziął
--   todo         – przypisane do pracownika, ale jeszcze nie zaczęte
--   in_progress  – pracownik nad nim pracuje
--   problem      – pracownik zgłosił problem (opis w problem_note)
--   done         – zakończone
-- Czasy zapisujemy jako tekst "RRRR-MM-DD GG:MM:SS".
CREATE TABLE tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT NOT NULL,
    description  TEXT NOT NULL DEFAULT '',
    status       TEXT NOT NULL CHECK (status IN ('queue', 'todo', 'in_progress', 'problem', 'done')),
    problem_note TEXT,
    created_by   INTEGER NOT NULL REFERENCES users(id),
    assigned_to  INTEGER REFERENCES users(id),        -- puste, dopóki task jest w kolejce
    created_at   TEXT NOT NULL,                       -- kiedy szef dodał task
    started_at   TEXT,                                -- kiedy pracownik zaczął (wtedy rusza licznik)
    finished_at  TEXT,                                -- kiedy pracownik skończył
    due_at       TEXT                                 -- planowany termin zakończenia
);

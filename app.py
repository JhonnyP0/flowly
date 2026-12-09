
import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from db import close_db, get_db, now

app = Flask(__name__)


app.config["SECRET_KEY"] = os.environ["FLOWLY_SECRET_KEY"]
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

app.teardown_appcontext(close_db)

HOME = {"admin": "admin_panel", "boss": "boss_panel", "employee": "employee_panel"}

ROLE_NAMES = {"admin": "Administrator", "boss": "Szef", "employee": "Pracownik"}
STATUS_NAMES = {
    "queue": "W kolejce",
    "todo": "Do zrobienia",
    "in_progress": "W trakcie",
    "problem": "Problem",
    "done": "Zakończone",
}

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def to_datetime(text):
    """Zamienia tekst z bazy ("2026-12-07 14:30:00") na obiekt datetime."""
    return datetime.strptime(text, TIME_FORMAT)


def duration(start, end=None):
    """Czas między dwoma momentami jako czytelny tekst, np. "2 dni 3 h" albo "15 min".

    Jeśli `end` jest puste, liczymy do teraz – tak działa „licznik na żywo”.
    """
    if not start:
        return "—"
    end_time = to_datetime(end) if end else datetime.now()
    minutes = int((end_time - to_datetime(start)).total_seconds() // 60)

    days, minutes = divmod(minutes, 60 * 24)
    hours, minutes = divmod(minutes, 60)
    if days:
        return f"{days} dni {hours} h"
    if hours:
        return f"{hours} h {minutes} min"
    return f"{minutes} min"


def is_overdue(task):
    """Czy termin minął, a zadanie wciąż nie jest skończone."""
    return task["due_at"] and task["status"] != "done" and to_datetime(task["due_at"]) < datetime.now()


def short_time(text):
    """ "2026-12-07 14:30:00" -> "07.12 14:30" – krócej do wyświetlania w tabelach."""
    return to_datetime(text).strftime("%d.%m %H:%M") if text else "—"

app.jinja_env.globals.update(
    role_names=ROLE_NAMES,
    status_names=STATUS_NAMES,
    duration=duration,
    is_overdue=is_overdue,
    short_time=short_time,
)


def check_new_user(username, full_name, password):
    """Sprawdza dane nowego konta. Zwraca opis błędu albo None, jeśli wszystko OK."""
    if not username or not full_name:
        return "Login i imię i nazwisko są wymagane."
    if len(password) < 8:
        return "Hasło musi mieć co najmniej 8 znaków."
    return None


def create_user(username, full_name, password, role, position_id):
    """Dodaje użytkownika do bazy. Zwraca True, jeśli się udało."""
    try:
        get_db().execute(
            "INSERT INTO users (username, password_hash, full_name, role, position_id, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (username, generate_password_hash(password), full_name, role, position_id, now()),
        )
        get_db().commit()
        return True
    except sqlite3.IntegrityError:
        return False

@app.before_request
def load_user():
    """Przed każdym zapytaniem: jeśli ktoś jest zalogowany, wczytaj go do g.user."""
    user_id = session.get("user_id")
    g.user = None
    if user_id is not None:
        g.user = get_db().execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


def login_required(role):
    """Dekorator: wpuszcza tylko zalogowanego użytkownika z podaną rolą.

    Dekorator „owija” funkcję widoku: najpierw wykonuje sprawdzenie,
    a dopiero jeśli wszystko się zgadza, wywołuje właściwy widok.
    """
    def decorator(view):
        @wraps(view) 
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("login"))
            if g.user["role"] != role:
                return render_template("error.html", message="Nie masz dostępu do tej strony."), 403
            return view(*args, **kwargs)
        return wrapped
    return decorator


@app.route("/")
def index():
    if g.user is None:
        return redirect(url_for("login"))
    return redirect(url_for(HOME[g.user["role"]]))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        user = get_db().execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Nieprawidłowy login lub hasło.", "error")
            return render_template("login.html"), 401

        session.clear()
        session["user_id"] = user["id"]
        return redirect(url_for("index"))

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/admin")
@login_required("admin")
def admin_panel():
    db = get_db()
    positions = db.execute(
        "SELECT p.id, p.name, COUNT(u.id) AS people FROM positions p"
        " LEFT JOIN users u ON u.position_id = p.id GROUP BY p.id ORDER BY p.name"
    ).fetchall()
    users = db.execute(
        "SELECT u.*, p.name AS position FROM users u"
        " LEFT JOIN positions p ON p.id = u.position_id ORDER BY u.role, u.full_name"
    ).fetchall()
    return render_template("admin.html", positions=positions, users=users)


@app.route("/admin/positions", methods=["POST"])
@login_required("admin")
def add_position():
    name = request.form["name"].strip()
    if not name:
        flash("Podaj nazwę stanowiska.", "error")
    else:
        try:
            get_db().execute("INSERT INTO positions (name) VALUES (?)", (name,))
            get_db().commit()
            flash(f"Dodano stanowisko „{name}”.", "success")
        except sqlite3.IntegrityError:
            flash("Takie stanowisko już istnieje.", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/positions/<int:position_id>/delete", methods=["POST"])
@login_required("admin")
def delete_position(position_id):
    try:
        get_db().execute("DELETE FROM positions WHERE id = ?", (position_id,))
        get_db().commit()
        flash("Usunięto stanowisko.", "success")
    except sqlite3.IntegrityError:
        flash("Nie można usunąć stanowiska, które jest przypisane do pracowników.", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/users", methods=["POST"])
@login_required("admin")
def admin_add_user():
    username = request.form["username"].strip()
    full_name = request.form["full_name"].strip()
    password = request.form["password"]
    role = request.form["role"]
    position_id = request.form.get("position_id") or None 
    if role not in ROLE_NAMES:
        abort(400)

    error = check_new_user(username, full_name, password)
    if error:
        flash(error, "error")
    elif create_user(username, full_name, password, role, position_id):
        flash(f"Utworzono konto {username}.", "success")
    else:
        flash("Ten login jest już zajęty.", "error")
    return redirect(url_for("admin_panel"))


@app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@login_required("admin")
def delete_user(user_id):
    if user_id == g.user["id"]:
        flash("Nie możesz usunąć własnego konta.", "error")
        return redirect(url_for("admin_panel"))
    try:
        get_db().execute("DELETE FROM users WHERE id = ?", (user_id,))
        get_db().commit()
        flash("Usunięto konto.", "success")
    except sqlite3.IntegrityError:
        flash("Nie można usunąć konta, które ma przypisane lub utworzone zadania.", "error")
    return redirect(url_for("admin_panel"))


# =====================================================================
# 4. Panel szefa – zadania i pracownicy
# =====================================================================

@app.route("/boss")
@login_required("boss")
def boss_panel():
    db = get_db()
    # Opcjonalny filtr z adresu, np. /boss?status=problem
    status = request.args.get("status", "")

    query = ("SELECT t.*, u.full_name AS employee FROM tasks t"
             " LEFT JOIN users u ON u.id = t.assigned_to")
    params = []
    if status in STATUS_NAMES:
        query += " WHERE t.status = ?"
        params.append(status)
    query += (" ORDER BY CASE t.status WHEN 'problem' THEN 0 WHEN 'queue' THEN 1 WHEN 'todo' THEN 2"
              " WHEN 'in_progress' THEN 3 ELSE 4 END, t.created_at DESC")
    tasks = db.execute(query, params).fetchall()

    counts = {s: 0 for s in STATUS_NAMES}
    for row in db.execute("SELECT status, COUNT(*) AS n FROM tasks GROUP BY status"):
        counts[row["status"]] = row["n"]

    employees = db.execute(
        "SELECT id, full_name FROM users WHERE role = 'employee' ORDER BY full_name"
    ).fetchall()
    return render_template("boss.html", tasks=tasks, counts=counts, employees=employees, current=status)


@app.route("/boss/tasks", methods=["POST"])
@login_required("boss")
def add_task():
    title = request.form["title"].strip()
    description = request.form["description"].strip()
    due = request.form.get("due_at", "")
    assigned_to = request.form.get("assigned_to", "")

    if not title:
        flash("Podaj tytuł zadania.", "error")
        return redirect(url_for("boss_panel"))

    due_at = due.replace("T", " ") + ":00" if due else None

    if assigned_to == "queue":
        status, employee_id = "queue", None
    else:
        employee = get_db().execute(
            "SELECT id FROM users WHERE id = ? AND role = 'employee'", (assigned_to,)
        ).fetchone()
        if employee is None:
            flash("Wybierz pracownika albo kolejkę.", "error")
            return redirect(url_for("boss_panel"))
        status, employee_id = "todo", employee["id"]

    get_db().execute(
        "INSERT INTO tasks (title, description, status, created_by, assigned_to, created_at, due_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?)",
        (title, description, status, g.user["id"], employee_id, now(), due_at),
    )
    get_db().commit()
    flash("Dodano zadanie.", "success")
    return redirect(url_for("boss_panel"))


@app.route("/boss/tasks/<int:task_id>/delete", methods=["POST"])
@login_required("boss")
def delete_task(task_id):
    get_db().execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    get_db().commit()
    flash("Usunięto zadanie.", "success")
    return redirect(url_for("boss_panel"))


@app.route("/boss/employees", methods=["GET", "POST"])
@login_required("boss")
def boss_employees():
    db = get_db()
    if request.method == "POST":
        username = request.form["username"].strip()
        full_name = request.form["full_name"].strip()
        password = request.form["password"]
        position_id = request.form.get("position_id")

        position = db.execute("SELECT id FROM positions WHERE id = ?", (position_id,)).fetchone()
        error = check_new_user(username, full_name, password)
        if position is None:
            error = "Wybierz stanowisko."
        if error:
            flash(error, "error")
        elif create_user(username, full_name, password, "employee", position["id"]):
            flash(f"Dodano pracownika {full_name}.", "success")
        else:
            flash("Ten login jest już zajęty.", "error")
        return redirect(url_for("boss_employees"))

    employees = db.execute(
        "SELECT u.id, u.full_name, u.username, p.name AS position,"
        " SUM(t.status IN ('todo', 'in_progress', 'problem')) AS open_tasks,"
        " SUM(t.status = 'done') AS done_tasks"
        " FROM users u"
        " LEFT JOIN positions p ON p.id = u.position_id"
        " LEFT JOIN tasks t ON t.assigned_to = u.id"
        " WHERE u.role = 'employee' GROUP BY u.id ORDER BY u.full_name"
    ).fetchall()
    positions = db.execute("SELECT * FROM positions ORDER BY name").fetchall()
    return render_template("boss_employees.html", employees=employees, positions=positions)

@app.route("/employee")
@login_required("employee")
def employee_panel():
    db = get_db()
    open_tasks = db.execute(
        "SELECT * FROM tasks WHERE assigned_to = ? AND status != 'done'"
        " ORDER BY CASE WHEN due_at IS NULL THEN 1 ELSE 0 END, due_at, created_at",
        (g.user["id"],),
    ).fetchall()
    done_tasks = db.execute(
        "SELECT * FROM tasks WHERE assigned_to = ? AND status = 'done' ORDER BY finished_at DESC LIMIT 10",
        (g.user["id"],),
    ).fetchall()
    queue_count = db.execute("SELECT COUNT(*) FROM tasks WHERE status = 'queue'").fetchone()[0]
    return render_template("employee.html", open_tasks=open_tasks, done_tasks=done_tasks, queue_count=queue_count)


def get_my_task(task_id):
    """Pobiera zadanie, ale TYLKO jeśli należy do zalogowanego pracownika.

    Bez warunku assigned_to = ? każdy pracownik mógłby zmienić cudze zadanie,
    podmieniając numer w adresie (/tasks/5/start -> /tasks/6/start). To podatność IDOR.
    """
    task = get_db().execute(
        "SELECT * FROM tasks WHERE id = ? AND assigned_to = ?", (task_id, g.user["id"])
    ).fetchone()
    if task is None:
        abort(404) 
    return task


@app.route("/tasks/<int:task_id>/start", methods=["POST"])
@login_required("employee")
def start_task(task_id):
    task = get_my_task(task_id)
    if task["status"] == "todo":
        get_db().execute("UPDATE tasks SET status = 'in_progress', started_at = ? WHERE id = ?", (now(), task_id))
    elif task["status"] == "problem":
        get_db().execute("UPDATE tasks SET status = 'in_progress', problem_note = NULL WHERE id = ?", (task_id,))
    get_db().commit()
    return redirect(url_for("employee_panel"))


@app.route("/tasks/<int:task_id>/finish", methods=["POST"])
@login_required("employee")
def finish_task(task_id):
    task = get_my_task(task_id)
    if task["status"] in ("in_progress", "problem"):
        get_db().execute(
            "UPDATE tasks SET status = 'done', finished_at = ?, problem_note = NULL WHERE id = ?", (now(), task_id)
        )
        get_db().commit()
        flash("Zadanie zakończone.", "success")
    return redirect(url_for("employee_panel"))


@app.route("/tasks/<int:task_id>/problem", methods=["POST"])
@login_required("employee")
def report_problem(task_id):
    task = get_my_task(task_id)
    note = request.form["note"].strip()
    if not note:
        flash("Opisz krótko, na czym polega problem.", "error")
    elif task["status"] == "in_progress":
        get_db().execute("UPDATE tasks SET status = 'problem', problem_note = ? WHERE id = ?", (note, task_id))
        get_db().commit()
        flash("Zgłoszono problem – szef go zobaczy.", "success")
    return redirect(url_for("employee_panel"))


@app.route("/queue")
@login_required("employee")
def queue():
    tasks = get_db().execute(
        "SELECT t.*, u.full_name AS author FROM tasks t JOIN users u ON u.id = t.created_by"
        " WHERE t.status = 'queue' ORDER BY t.created_at"
    ).fetchall()
    return render_template("queue.html", tasks=tasks)


@app.route("/queue/<int:task_id>/take", methods=["POST"])
@login_required("employee")
def take_task(task_id):
    cursor = get_db().execute(
        "UPDATE tasks SET status = 'in_progress', assigned_to = ?, started_at = ?"
        " WHERE id = ? AND status = 'queue'",
        (g.user["id"], now(), task_id),
    )
    get_db().commit()
    if cursor.rowcount == 1:
        flash("Zadanie jest Twoje – licznik czasu wystartował.", "success")
        return redirect(url_for("employee_panel"))
    flash("Ktoś był szybszy – tego zadania nie ma już w kolejce.", "error")
    return redirect(url_for("queue"))

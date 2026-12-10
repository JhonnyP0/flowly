# Flowly

**Flowly** is a task management web app for small companies. It connects three groups of people –
an administrator who configures the company structure, managers who hand out work, and employees who do it –
and keeps track of how long every task waited and how long it took.

The goal was a tool simple enough to use without training: no boards to configure, no plugins,
just “who does what, since when, and is anything stuck”.

## What it does

### For the administrator
- defines job positions used in the company (HR, Finance, IT…)
- creates accounts for managers and employees and assigns their positions
- removes positions and accounts that are no longer in use (the app won't allow removing data that is still referenced)

### For the manager
- adds new employees and picks their position from the list prepared by the administrator
- creates tasks with a description and an optional due date
- either assigns a task to a specific person or puts it into a shared **queue**
- sees every task with its status, owner and two timers:
  - **untouched** – how long the task waited before anyone started it
  - **in progress** – how long the work has taken so far
- spots problems immediately: blocked tasks are shown first, overdue deadlines are highlighted
- filters the list by status with one click and sees how many open and finished tasks each employee has

### For the employee
- sees their own tasks sorted by deadline
- starts a task (the timer begins), finishes it, or reports a problem with a short description
- picks up tasks from the shared queue – the oldest ones are shown first

## Tech stack

Python · Flask · Jinja2 · SQLite · Gunicorn · Docker Compose

Pages are rendered on the server, every action is a plain HTML form – the app works without JavaScript.

## Notable solutions

- **Role-based access** – a single decorator guards every route; each role sees only its own panel.
- **IDOR protection** – an employee can only change tasks assigned to them. Changing the task number in the URL returns 404.
- **No double booking in the queue** – taking a task is one conditional SQL `UPDATE`, so when two people click at the same moment, only one of them gets the task.
- **Server-side validation** – roles, positions and assignees are checked against the database, never trusted from the form.
- **Time tracking without background jobs** – timestamps are stored when a task is created, started and finished; durations are calculated on every page view.
- **Secure basics** – hashed passwords, parameterized SQL queries, `SameSite` session cookies, session reset on login, logout via POST.
- **Container ready** – non-root Docker image, database kept in a named volume, secrets in `.env`.

## Live demo

https://flowly.janpach.com

| Role | Login | Password |
|---|---|---|
| Manager | `szef-demo` | `demo1234` |
| Employee | `pracownik-demo` | `demo1234` |

Demo data is reset every night, so feel free to click around – add, start, finish or delete tasks.

## Running locally

```bash
git clone https://github.com/JhonnyP0/flowly.git
cd flowly
cp .env.example .env            # put a random FLOWLY_SECRET_KEY inside
docker compose up --build -d
docker compose run --rm web python init_db.py    # first run: database + admin account
docker compose run --rm web python seed_demo.py  # optional: demo accounts and sample tasks
```

The app runs at http://localhost:8000.

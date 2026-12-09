# ClubBoard: project brief

A chess club tournament manager for CSCI 39500 Database Design (Prof. Maryash).
Players sign up and register for tournaments; any user can create a tournament and becomes its director, who starts it and records results.
Nobody plays chess in the app: games happen offline and the director enters who won.

## Hard course requirements (do not drift from these)
- Three-tier app: Flask + Jinja templates (frontend), RESTful Flask API (backend), SQLite (database).
- 4 to 6 tables, normalized to 3NF. This project has exactly 6.
- Hosted live on PythonAnywhere. Use an absolute path to the DB file there.
- Must show course topics: joins, subqueries, set operations, aggregates, window functions, keys and constraints, transactions, two relationships between the same tables.

## Tech choices
- Python 3 + Flask. Raw SQL through the `sqlite3` module. No ORM (the SQL is the point of the course).
- Always parameterized queries (`?` or `:name`). Never build SQL with f-strings.
- Run `PRAGMA foreign_keys = ON` on every connection.
- Passwords: `werkzeug.security.generate_password_hash` / `check_password_hash`. Sessions via Flask `session`.
- Every HTML form POST carries a per-session CSRF token (`csrf_token()` in templates, checked in `auth.py`). The JSON API under `/api` is exempt. Logout is POST-only.
- `SECRET_KEY` comes from the environment (set in the PythonAnywhere WSGI file); never commit it.
- Keep it simple: no JavaScript frameworks. Plain forms and Jinja. A small auto-refresh (meta refresh or a few lines of JS calling the REST API) is fine for the live demo.

## Project layout
```
app.py          create_app(), registers blueprints
db.py           get_db(), init_db(), DB path (absolute on PythonAnywhere)
queries.py      every SQL string lives here, one function per query
auth.py         signup, login, logout, @login_required, CSRF check
actions.py      business rules shared by web.py and api.py (raise ActionError(status, message))
web.py          HTML routes (Jinja templates)
api.py          REST API blueprint under /api
pairing.py      round-robin generator (pure Python, no DB calls)
seed.py         rebuilds chess.db from schema.sql and adds demo data
schema.sql      the 6 tables, indexes, trigger, view
queries.sql     reference copies of the showcase queries
templates/      base.html, signup, login, tournaments, tournament, new_tournament, confirm_result, my_games, error
static/         style.css
tests/          pytest suite (each test gets a freshly seeded temp DB)
deploy/         pythonanywhere_wsgi.py template (SECRET_KEY filled in on the server only)
```

## Schema (see schema.sql, already written and tested)
Tables: `player`, `venue`, `tournament`, `registration`, `round`, `game`.
- `player.role` is `'player'` or `'director'` (kept for the CHECK demo; permissions use `tournament.director_id`, not this).
- `tournament.director_id` -> player and `registration.player_id` -> player: two relationships between the same pair of tables.
- `game.white_id` and `game.black_id` both -> player: two more.
- `venue` holds address and capacity, so tournaments do not repeat them (3NF).
- `game.result` is NULL until played, else `'1-0'`, `'0-1'` or `'1/2-1/2'`.
- View `player_game` flattens each game into one row per player (points 1 / 0.5 / 0). Standings are built on it.
- Trigger `trg_registration_capacity` stops registration past the venue's capacity.
- Tournament status flow: `open` -> `in_progress` -> `completed`.

## Roles and permissions
Director is per tournament, not per account: any logged-in user can create a tournament and becomes its director (`tournament.director_id`).
`player.role` stays in the schema (with its CHECK) but is NOT used for permissions.

| Action | Any logged-in user | Director of that tournament |
|---|---|---|
| Browse tournaments, standings, matchups | yes | yes |
| Register / withdraw (only while status = open) | yes, except in a tournament they direct | no (403 in their own tournament) |
| See own games | yes | yes |
| Create tournament | yes (they become its director) | n/a |
| Start tournament, record results, close it | no | yes (`tournament.director_id` = current user) |

Enforce with `@login_required` plus an ownership check. Return 403 on a violation.

## Business rules
- Round-robin: every registered (non-withdrawn) player plays every other player once.
  Use the circle method in `pairing.py`. With an odd count, one player sits out each round (no game row).
  Set `num_rounds` = N-1 (or N for odd N) when the director starts the tournament.
- Starting a tournament creates all round and game rows in ONE transaction and sets status to `in_progress`.
  Needs at least 2 players.
- Recording a result is allowed only if the game has no result yet and the tournament is `in_progress`.
  In the web UI the director picks White wins / Draw / Black wins, then confirms on a separate page (`/games/<id>/confirm`) before it is saved. Results cannot be edited afterwards.
- Status changes use a guarded `UPDATE ... WHERE status = <expected>` inside the transaction, so a double-clicked Start or Close returns 409 instead of failing.
- A new tournament's date cannot be in the past (400). Only `seed.py` bypasses this (`allow_past=True`); seed dates are relative to today.
- When every game has a result, the director may close the tournament (status `completed`).
- Alternate colors where possible: for the pair in each slot, give White to whoever has had fewer Whites.
- Venue is free text: the creator types a venue name and a capacity (city and address optional, stored as empty text if blank).
  A name that matches an existing venue (case-insensitive) is reused; if the capacity differs, return 409. Otherwise a new `venue` row is created in the same transaction as the tournament.
  A director cannot register for or play in their own tournament (403).

## Topic -> feature map (for the presentation)
| Topic | Where it shows up |
|---|---|
| Joins | tournament page: games with both player names |
| Subqueries / NOT EXISTS | "players who registered but have not played" and seat counts |
| Two relationships between the same tables | director vs registered player; white vs black |
| Set operations | EXCEPT query in queries.sql |
| Aggregates (SUM, COUNT, GROUP BY) | score, games played, seats left |
| Window functions | `RANK() OVER (ORDER BY score DESC)` for standings |
| Keys and constraints | PK/FK, UNIQUE, CHECK (role, status, result), trigger |
| Views | `player_game` |
| Transactions | start tournament (create all rounds and games) |

## REST API
- `GET /api/tournaments`, `GET /api/tournaments/<id>`
- `GET /api/tournaments/<id>/standings`, `GET /api/tournaments/<id>/games`
- `POST /api/tournaments` (any user), `POST /api/tournaments/<id>/register`, `DELETE /api/tournaments/<id>/register` (not the tournament's director)
- `POST /api/tournaments/<id>/start` (director), `PUT /api/games/<id>/result` (director)
- `GET /api/me/games`
- JSON in and out, proper status codes (201 created, 400 bad input, 401/403 auth, 404, 409 conflict).

## Demo plan
Seed: 1 director (`director` / `demo1234`), about 6 players (`player1`..`player6` / `demo1234`), 2 venues, one finished tournament, one open tournament with 3 players registered.
Live: sign up a new user, register, switch to the director window, start the tournament, enter results, watch standings re-rank.

## Working style
- Build in small steps and run the app after each one. Do not add features that are not listed here.
- Keep SQL in `queries.py`, not scattered through routes.
- If a requirement is unclear, ask before adding tables or columns. The 6-table limit is hard.

## Naming conventions
snake_case everywhere, singular table names, primary keys named `<table>_id`, foreign keys named after the column they reference (exceptions: `director_id`, `white_id`, `black_id`, which all point to `player`).
If the course's Naming Convention Style Guide is pasted below, follow it over these defaults.

# ClubBoard

A chess club tournament manager built for CSCI 39500 Database Design.
Players sign up and register for tournaments. Whoever creates a tournament is its director: they start it, enter each game's result, and close it. Games are played offline; the app handles sign-ups, round-robin pairings and standings.

**Stack:** Flask + Jinja (frontend), a REST API under `/api` (backend), SQLite with raw SQL (database). Six tables in 3NF; see `schema.sql`.

## Run it locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py              # (re)builds chess.db with demo data
.venv/bin/flask --app app run         # http://127.0.0.1:5000
```

Run `seed.py` again any time to reset the data.

**Demo logins** (password `demo1234` for all): `director`, `player1` … `player6`.

Seed data: a completed tournament (Fall Classic, 4 players) and an open one (Winter Open, 3 players, directed by `director`). Dates are relative to today.

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

Each test runs against its own freshly seeded temporary database.

## Live demo script

1. Window A: sign up as a new user, open **Winter Open**, click **Register**.
2. Window B (private window): log in as `director`, open Winter Open, click **Start tournament**.
3. In window B, for each game click **White wins / Draw / Black wins**, check the confirm page, click **Confirm**.
4. Window A refreshes every 10 seconds: standings re-rank as results come in.
5. When every game has a result, click **Close tournament** in window B. The champion banner appears.

## Rules

- Round-robin: every registered player plays every other once (circle method in `pairing.py`). With an odd count one player sits out each round.
- Win = 1 point, draw = 0.5, loss = 0. Highest score wins; ties share a rank.
- Only the tournament's director starts it, records results and closes it. A director cannot play in their own tournament.
- A result cannot be changed once confirmed.
- Venue capacity limits registrations (database trigger).

## Course topics: where to find them

| Topic | Where |
|---|---|
| Joins | `queries.games_for_tournament` (game, round, and `player` twice for White and Black), `queries.get_game_detail` |
| Subqueries | seats left (correlated subquery) and `joined` (EXISTS) in `queries._TOURNAMENT_SELECT`; `queries.not_played_not_exists` (NOT EXISTS) |
| Set operations | `queries.registered_not_played` (EXCEPT) |
| Aggregates | `queries.standings` (SUM, COUNT, GROUP BY), `queries.count_unplayed_games` |
| Window functions | `queries.standings`: `RANK() OVER (ORDER BY score DESC)` |
| Views | `player_game` in `schema.sql` (one row per player per game, with points) |
| Keys and constraints | `schema.sql`: PK/FK, UNIQUE, CHECK on role, status and result, capacity trigger |
| Transactions | `actions.start_tournament` (status + all rounds + games, all or nothing); `actions.create_tournament` (new venue + tournament) |
| Two relationships between the same tables | `tournament.director_id` and `registration.player_id` both point to `player`; so do `game.white_id` and `game.black_id` |

Reference copies of the showcase queries are in `queries.sql`.

## REST API

| Method | Path | Who |
|---|---|---|
| GET | `/api/tournaments`, `/api/tournaments/<id>`, `/api/tournaments/<id>/standings`, `/api/tournaments/<id>/games` | anyone |
| POST | `/api/login` | anyone |
| POST | `/api/tournaments` | logged in (becomes the director) |
| POST / DELETE | `/api/tournaments/<id>/register` | logged in, not that tournament's director |
| POST | `/api/tournaments/<id>/start`, `/api/tournaments/<id>/close` | that tournament's director |
| PUT | `/api/games/<id>/result` (`{"result": "1-0"}`) | that tournament's director |
| GET | `/api/me/games` | logged in |

Status codes: 201 created, 400 bad input, 401 not logged in, 403 not allowed, 404 not found, 409 conflict.

## Deploy to PythonAnywhere

These steps assume the username `shohruz`. Adjust the paths if yours differs.

1. **Bash console** (Consoles tab → Bash):
   ```bash
   git clone https://github.com/Shohruz7/Chess-Tour.git
   cd Chess-Tour
   python3.12 -m venv .venv            # use the same Python version you pick in step 2
   .venv/bin/pip install -r requirements.txt
   .venv/bin/python seed.py
   python3 -c "import secrets; print(secrets.token_hex(32))"   # copy this for SECRET_KEY
   ```
   If the GitHub repo is private, `git clone` asks for credentials: use a GitHub personal access token as the password, or make the repo public.
2. **Web tab** → Add a new web app → **Manual configuration** → the same Python version as the venv.
3. On the web app page:
   - **Source code** and **Working directory**: `/home/shohruz/Chess-Tour`
   - **Virtualenv**: `/home/shohruz/Chess-Tour/.venv`
   - **Static files**: URL `/static/` → directory `/home/shohruz/Chess-Tour/static`
4. Click the **WSGI configuration file** link, replace its contents with `deploy/pythonanywhere_wsgi.py`, and paste the random string from step 1 as `SECRET_KEY`. Save.
5. Click **Reload**, then open `https://shohruz.pythonanywhere.com`.

**Updating later:** in a Bash console run `cd ~/Chess-Tour && git pull`, then click **Reload** on the Web tab. Run `.venv/bin/python seed.py` only if you want to reset the data.

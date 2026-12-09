"""Every SQL string lives here. All parameterized. Each function takes a db connection."""


# ---------- player ----------
def get_player_by_username(db, username):
    return db.execute("SELECT * FROM player WHERE username = ?", (username,)).fetchone()


def get_player(db, player_id):
    return db.execute("SELECT * FROM player WHERE player_id = ?", (player_id,)).fetchone()


def create_player(db, username, password_hash, full_name, role="player"):
    cur = db.execute(
        "INSERT INTO player (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
        (username, password_hash, full_name, role),
    )
    return cur.lastrowid


# ---------- venue ----------
def list_venues(db):
    return db.execute("SELECT * FROM venue ORDER BY name").fetchall()


def get_venue(db, venue_id):
    return db.execute("SELECT * FROM venue WHERE venue_id = ?", (venue_id,)).fetchone()


def get_venue_by_name(db, name):
    return db.execute("SELECT * FROM venue WHERE lower(name) = lower(?)", (name,)).fetchone()


def create_venue(db, name, address, city, capacity):
    cur = db.execute(
        "INSERT INTO venue (name, address, city, capacity) VALUES (?, ?, ?, ?)",
        (name, address, city, capacity),
    )
    return cur.lastrowid


# ---------- tournament ----------
# Seats left uses a correlated subquery; director name comes from the 2nd relationship to player.
_TOURNAMENT_SELECT = """
SELECT t.tournament_id, t.name, t.event_date, t.num_rounds, t.status,
       t.director_id, d.full_name AS director_name,
       v.venue_id, v.name AS venue, v.city, v.capacity,
       v.capacity - (SELECT COUNT(*) FROM registration r
                     WHERE r.tournament_id = t.tournament_id AND r.withdrawn = 0) AS seats_left
FROM tournament t
JOIN player d ON d.player_id = t.director_id
JOIN venue v  ON v.venue_id = t.venue_id
"""


def list_tournaments(db):
    return db.execute(_TOURNAMENT_SELECT + " ORDER BY t.event_date DESC, t.tournament_id DESC").fetchall()


def get_tournament(db, tournament_id):
    return db.execute(_TOURNAMENT_SELECT + " WHERE t.tournament_id = ?", (tournament_id,)).fetchone()


def create_tournament(db, name, event_date, venue_id, director_id, status="open", num_rounds=1):
    # num_rounds is a placeholder (CHECK >= 1) until the tournament starts.
    cur = db.execute(
        "INSERT INTO tournament (name, event_date, num_rounds, status, director_id, venue_id) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (name, event_date, num_rounds, status, director_id, venue_id),
    )
    return cur.lastrowid


def set_status(db, tournament_id, status):
    db.execute("UPDATE tournament SET status = ? WHERE tournament_id = ?", (status, tournament_id))


def claim_status(db, tournament_id, from_status, to_status):
    # Guarded status change: only succeeds if the status is still from_status.
    # Returns 1 if this call made the change, 0 if someone else got there first.
    cur = db.execute(
        "UPDATE tournament SET status = ? WHERE tournament_id = ? AND status = ?",
        (to_status, tournament_id, from_status),
    )
    return cur.rowcount


def set_num_rounds(db, tournament_id, num_rounds):
    db.execute("UPDATE tournament SET num_rounds = ? WHERE tournament_id = ?", (num_rounds, tournament_id))


# ---------- registration ----------
def get_registration(db, tournament_id, player_id):
    return db.execute(
        "SELECT * FROM registration WHERE tournament_id = ? AND player_id = ?",
        (tournament_id, player_id),
    ).fetchone()


def insert_registration(db, tournament_id, player_id):
    # The capacity trigger fires here (INSERT only).
    cur = db.execute(
        "INSERT INTO registration (tournament_id, player_id) VALUES (?, ?)",
        (tournament_id, player_id),
    )
    return cur.lastrowid


def set_withdrawn(db, tournament_id, player_id, withdrawn):
    db.execute(
        "UPDATE registration SET withdrawn = ? WHERE tournament_id = ? AND player_id = ?",
        (withdrawn, tournament_id, player_id),
    )


def count_active_registrations(db, tournament_id):
    return db.execute(
        "SELECT COUNT(*) FROM registration WHERE tournament_id = ? AND withdrawn = 0",
        (tournament_id,),
    ).fetchone()[0]


def registered_players(db, tournament_id):
    return db.execute(
        "SELECT p.player_id, p.full_name, p.username FROM registration reg "
        "JOIN player p ON p.player_id = reg.player_id "
        "WHERE reg.tournament_id = ? AND reg.withdrawn = 0 ORDER BY p.full_name",
        (tournament_id,),
    ).fetchall()


# ---------- rounds and games ----------
def insert_round(db, tournament_id, round_no):
    cur = db.execute(
        "INSERT INTO round (tournament_id, round_no) VALUES (?, ?)", (tournament_id, round_no)
    )
    return cur.lastrowid


def insert_game(db, round_id, white_id, black_id, result=None):
    cur = db.execute(
        "INSERT INTO game (round_id, white_id, black_id, result) VALUES (?, ?, ?, ?)",
        (round_id, white_id, black_id, result),
    )
    return cur.lastrowid


def games_for_tournament(db, tournament_id):
    # Join: game -> round, and player twice (white and black)
    return db.execute(
        "SELECT g.game_id, r.round_no, g.white_id, w.full_name AS white, "
        "       g.black_id, b.full_name AS black, g.result "
        "FROM game g "
        "JOIN round r  ON r.round_id = g.round_id "
        "JOIN player w ON w.player_id = g.white_id "
        "JOIN player b ON b.player_id = g.black_id "
        "WHERE r.tournament_id = ? ORDER BY r.round_no, g.game_id",
        (tournament_id,),
    ).fetchall()


def get_game_with_tournament(db, game_id):
    return db.execute(
        "SELECT g.game_id, g.result, r.tournament_id, t.status, t.director_id "
        "FROM game g JOIN round r ON r.round_id = g.round_id "
        "JOIN tournament t ON t.tournament_id = r.tournament_id WHERE g.game_id = ?",
        (game_id,),
    ).fetchone()


def get_game_detail(db, game_id):
    # Game with its round, tournament and both player names (two joins to player)
    return db.execute(
        "SELECT g.game_id, g.result, r.round_no, t.tournament_id, t.name AS tournament, "
        "       t.status, t.director_id, w.full_name AS white, b.full_name AS black "
        "FROM game g "
        "JOIN round r      ON r.round_id = g.round_id "
        "JOIN tournament t ON t.tournament_id = r.tournament_id "
        "JOIN player w     ON w.player_id = g.white_id "
        "JOIN player b     ON b.player_id = g.black_id "
        "WHERE g.game_id = ?",
        (game_id,),
    ).fetchone()


def set_result(db, game_id, result):
    # "AND result IS NULL" guards against overwriting; caller checks rowcount.
    cur = db.execute(
        "UPDATE game SET result = ? WHERE game_id = ? AND result IS NULL", (result, game_id)
    )
    return cur.rowcount


def count_unplayed_games(db, tournament_id):
    return db.execute(
        "SELECT COUNT(*) FROM game g JOIN round r ON r.round_id = g.round_id "
        "WHERE r.tournament_id = ? AND g.result IS NULL",
        (tournament_id,),
    ).fetchone()[0]


def count_games(db, tournament_id):
    return db.execute(
        "SELECT COUNT(*) FROM game g JOIN round r ON r.round_id = g.round_id "
        "WHERE r.tournament_id = ?",
        (tournament_id,),
    ).fetchone()[0]


# ---------- showcase queries (copies live in queries.sql) ----------
def standings(db, tournament_id):
    # Window function + aggregates + LEFT JOIN on the player_game view
    return db.execute(
        "SELECT RANK() OVER (ORDER BY COALESCE(SUM(pg.points),0) DESC) AS place, "
        "       p.player_id, p.full_name, "
        "       COALESCE(SUM(pg.points),0) AS score, "
        "       COUNT(pg.points)           AS games_played "
        "FROM registration reg "
        "JOIN player p ON p.player_id = reg.player_id "
        "LEFT JOIN player_game pg ON pg.player_id = p.player_id AND pg.tournament_id = reg.tournament_id "
        "WHERE reg.tournament_id = ? AND reg.withdrawn = 0 "
        "GROUP BY p.player_id "
        "ORDER BY place, p.full_name",
        (tournament_id,),
    ).fetchall()


def my_games(db, player_id):
    return db.execute(
        "SELECT t.tournament_id, t.name AS tournament, r.round_no, "
        "       CASE WHEN g.white_id = :pid THEN 'White' ELSE 'Black' END AS color, "
        "       o.full_name AS opponent, g.result "
        "FROM game g "
        "JOIN round r ON r.round_id = g.round_id "
        "JOIN tournament t ON t.tournament_id = r.tournament_id "
        "JOIN player o ON o.player_id = CASE WHEN g.white_id = :pid THEN g.black_id ELSE g.white_id END "
        "WHERE :pid IN (g.white_id, g.black_id) "
        "ORDER BY t.event_date DESC, r.round_no",
        {"pid": player_id},
    ).fetchall()


def open_tournaments_for_player(db, player_id):
    return db.execute(
        "SELECT t.tournament_id, t.name, t.event_date, v.name AS venue, "
        "       v.capacity - COUNT(CASE WHEN reg.withdrawn = 0 THEN 1 END) AS seats_left, "
        "       MAX(CASE WHEN reg.player_id = :pid AND reg.withdrawn = 0 THEN 1 ELSE 0 END) AS joined "
        "FROM tournament t "
        "JOIN venue v ON v.venue_id = t.venue_id "
        "LEFT JOIN registration reg ON reg.tournament_id = t.tournament_id "
        "WHERE t.status = 'open' "
        "GROUP BY t.tournament_id",
        {"pid": player_id},
    ).fetchall()


def registered_not_played(db, tournament_id):
    # Set operation (EXCEPT), then names
    return db.execute(
        "SELECT p.player_id, p.full_name FROM player p WHERE p.player_id IN ("
        "  SELECT player_id FROM registration WHERE tournament_id = :tid AND withdrawn = 0 "
        "  EXCEPT "
        "  SELECT player_id FROM player_game WHERE tournament_id = :tid) "
        "ORDER BY p.full_name",
        {"tid": tournament_id},
    ).fetchall()


def not_played_not_exists(db, tournament_id):
    # Subquery variant with NOT EXISTS
    return db.execute(
        "SELECT p.player_id, p.full_name FROM registration reg "
        "JOIN player p ON p.player_id = reg.player_id "
        "WHERE reg.tournament_id = ? AND reg.withdrawn = 0 "
        "  AND NOT EXISTS (SELECT 1 FROM player_game pg "
        "                  WHERE pg.player_id = reg.player_id AND pg.tournament_id = reg.tournament_id) "
        "ORDER BY p.full_name",
        (tournament_id,),
    ).fetchall()

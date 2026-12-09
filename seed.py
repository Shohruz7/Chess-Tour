"""Rebuild chess.db from schema.sql and add demo data. Run: python seed.py"""
import os
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

import actions
import db as database
import queries as q

PASSWORD = "demo1234"


def seed(path=None):
    path = path or database.DB_PATH
    if os.path.exists(path):
        os.remove(path)
    conn = database.connect(path)
    database.init_db(conn)
    pw = generate_password_hash(PASSWORD)

    with conn:
        director_id = q.create_player(conn, "director", pw, "Dana Director", "director")
        names = ["Alice Adams", "Bob Brown", "Carla Chen", "Dmitri Ivanov", "Elena Rossi", "Farid Karimov"]
        pids = [q.create_player(conn, f"player{i}", pw, n) for i, n in enumerate(names, start=1)]
        v_lib = q.create_venue(conn, "Public Library Hall", "123 Main St", "Queens", 8)
        v_club = q.create_venue(conn, "Downtown Chess Club", "45 King Ave", "Manhattan", 16)

    director = dict(q.get_player(conn, director_id))
    players = [dict(q.get_player(conn, p)) for p in pids]

    # Finished tournament: 4 players, all results in, then closed
    done = actions.create_tournament(conn, director, "Fall Classic",
                                     (date.today() - timedelta(days=30)).isoformat(), v_lib,
                                     allow_past=True)
    for p in players[:4]:
        actions.register(conn, p, done)
    actions.start_tournament(conn, director, done)
    cycle = ["1-0", "1/2-1/2", "0-1", "1-0", "1/2-1/2", "1-0"]
    for i, gm in enumerate(q.games_for_tournament(conn, done)):
        actions.record_result(conn, director, gm["game_id"], cycle[i % len(cycle)])
    actions.close_tournament(conn, director, done)

    # Open tournament: 3 players registered, ready to start live
    open_id = actions.create_tournament(conn, director, "Winter Open",
                                        (date.today() + timedelta(days=14)).isoformat(), v_club)
    for p in players[:3]:
        actions.register(conn, p, open_id)

    conn.close()
    print(f"Seeded {path}")
    print(f"  director / {PASSWORD}   player1..player6 / {PASSWORD}")


if __name__ == "__main__":
    seed()

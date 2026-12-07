import os
import sqlite3

from flask import g

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Absolute path (required on PythonAnywhere). Override with CHESS_DB if needed.
DB_PATH = os.environ.get("CHESS_DB", os.path.join(BASE_DIR, "chess.db"))
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")


def connect(path=None):
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def get_db():
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(conn):
    with open(SCHEMA_PATH) as f:
        conn.executescript(f.read())
    conn.execute("PRAGMA foreign_keys = ON")

"""Business rules shared by the HTML routes and the REST API."""
import sqlite3
from datetime import date

import pairing
import queries as q

VALID_RESULTS = ("1-0", "0-1", "1/2-1/2")


class ActionError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def _tournament_or_404(db, tournament_id):
    t = q.get_tournament(db, tournament_id)
    if t is None:
        raise ActionError(404, "tournament not found")
    return t


def _own_tournament(db, tournament_id, user):
    t = _tournament_or_404(db, tournament_id)
    if t["director_id"] != user["player_id"]:
        raise ActionError(403, "only the tournament's director can do this")
    return t


def _resolve_venue(db, venue_id, venue_name, capacity, address, city):
    """Return a venue_id: an existing venue (by id, or by name, case-insensitive) or a new one."""
    if venue_id not in (None, ""):
        try:
            venue_id = int(venue_id)
        except (TypeError, ValueError):
            raise ActionError(400, "venue_id must be an integer")
        if q.get_venue(db, venue_id) is None:
            raise ActionError(400, "unknown venue")
        return venue_id
    venue_name = (venue_name or "").strip()
    if not venue_name:
        raise ActionError(400, "venue name is required")
    try:
        capacity = int(capacity)
    except (TypeError, ValueError):
        raise ActionError(400, "capacity must be a whole number")
    if not 1 <= capacity <= 1000:
        raise ActionError(400, "capacity must be between 1 and 1000")
    existing = q.get_venue_by_name(db, venue_name)
    if existing is not None:
        if existing["capacity"] != capacity:
            raise ActionError(409, f"venue '{existing['name']}' already exists with capacity "
                                   f"{existing['capacity']}; use that capacity or a different name")
        return existing["venue_id"]
    return q.create_venue(db, venue_name, (address or "").strip(), (city or "").strip(), capacity)


def create_tournament(db, user, name, event_date, venue_id=None, venue_name=None,
                      capacity=None, address=None, city=None, allow_past=False):
    name = (name or "").strip()
    if not name:
        raise ActionError(400, "name is required")
    try:
        day = date.fromisoformat(event_date or "")
    except ValueError:
        raise ActionError(400, "event_date must be YYYY-MM-DD")
    if day < date.today() and not allow_past:  # allow_past is only used by seed.py
        raise ActionError(400, "event_date cannot be in the past")
    with db:  # new venue (if any) and the tournament are created together or not at all
        vid = _resolve_venue(db, venue_id, venue_name, capacity, address, city)
        return q.create_tournament(db, name, event_date, vid, user["player_id"])


def register(db, user, tournament_id):
    t = _tournament_or_404(db, tournament_id)
    if t["director_id"] == user["player_id"]:
        raise ActionError(403, "the director cannot play in their own tournament")
    if t["status"] != "open":
        raise ActionError(409, "registration is closed")
    reg = q.get_registration(db, tournament_id, user["player_id"])
    try:
        with db:
            if reg is None:
                q.insert_registration(db, tournament_id, user["player_id"])  # trigger checks capacity
            elif reg["withdrawn"]:
                # re-join is an UPDATE, so the INSERT trigger does not fire: check seats here
                if t["seats_left"] <= 0:
                    raise ActionError(409, "tournament is full")
                q.set_withdrawn(db, tournament_id, user["player_id"], 0)
            else:
                raise ActionError(409, "already registered")
    except sqlite3.IntegrityError as e:
        raise ActionError(409, str(e))


def withdraw(db, user, tournament_id):
    t = _tournament_or_404(db, tournament_id)
    if t["status"] != "open":
        raise ActionError(409, "cannot withdraw after the tournament has started")
    reg = q.get_registration(db, tournament_id, user["player_id"])
    if reg is None or reg["withdrawn"]:
        raise ActionError(409, "not registered")
    with db:
        q.set_withdrawn(db, tournament_id, user["player_id"], 1)


def start_tournament(db, user, tournament_id):
    t = _own_tournament(db, tournament_id, user)
    if t["status"] != "open":
        raise ActionError(409, "tournament already started")
    ids = [r["player_id"] for r in q.registered_players(db, tournament_id)]
    if len(ids) < 2:
        raise ActionError(409, "need at least 2 registered players")
    rounds = pairing.assign_colors(pairing.round_robin(ids))
    # ONE transaction: status change + all rounds + games, or nothing.
    # Claiming the status first makes a second (double-clicked) start fail cleanly.
    try:
        with db:
            if q.claim_status(db, tournament_id, "open", "in_progress") == 0:
                raise ActionError(409, "tournament already started")
            for round_no, games in enumerate(rounds, start=1):
                round_id = q.insert_round(db, tournament_id, round_no)
                for white, black in games:
                    q.insert_game(db, round_id, white, black)
            q.set_num_rounds(db, tournament_id, len(rounds))
    except sqlite3.IntegrityError:
        raise ActionError(409, "tournament already started")
    return len(rounds)


def record_result(db, user, game_id, result):
    g = q.get_game_with_tournament(db, game_id)
    if g is None:
        raise ActionError(404, "game not found")
    if g["director_id"] != user["player_id"]:
        raise ActionError(403, "only the tournament's director can record results")
    if result not in VALID_RESULTS:
        raise ActionError(400, "result must be one of 1-0, 0-1, 1/2-1/2")
    if g["status"] != "in_progress":
        raise ActionError(409, "tournament is not in progress")
    with db:
        if q.set_result(db, game_id, result) == 0:
            raise ActionError(409, "result already recorded")
    return g["tournament_id"]


def close_tournament(db, user, tournament_id):
    t = _own_tournament(db, tournament_id, user)
    if t["status"] != "in_progress":
        raise ActionError(409, "tournament is not in progress")
    if q.count_unplayed_games(db, tournament_id) > 0:
        raise ActionError(409, "some games have no result yet")
    with db:
        if q.claim_status(db, tournament_id, "in_progress", "completed") == 0:
            raise ActionError(409, "tournament is not in progress")

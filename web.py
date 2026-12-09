from flask import (Blueprint, abort, flash, g, redirect, render_template, request, url_for)

import actions
import queries as q
from actions import ActionError
from auth import login_required
from db import get_db

bp = Blueprint("web", __name__)


def _flash_error(e):
    flash(e.message)


@bp.route("/tournaments")
def tournaments():
    db = get_db()
    rows = q.list_tournaments(db)
    joined = set()
    if g.user:
        for t in rows:
            reg = q.get_registration(db, t["tournament_id"], g.user["player_id"])
            if reg and not reg["withdrawn"]:
                joined.add(t["tournament_id"])
    return render_template("tournaments.html", tournaments=rows, joined=joined)


@bp.route("/tournaments/new", methods=["GET", "POST"])
@login_required
def new_tournament():
    db = get_db()
    if request.method == "POST":
        try:
            f = request.form
            tid = actions.create_tournament(db, g.user, f.get("name"), f.get("event_date"),
                                            venue_name=f.get("venue_name"), capacity=f.get("capacity"),
                                            address=f.get("address"), city=f.get("city"))
            return redirect(url_for("web.tournament", tournament_id=tid))
        except ActionError as e:
            _flash_error(e)
    return render_template("new_tournament.html", venues=q.list_venues(db))


@bp.route("/tournaments/<int:tournament_id>")
def tournament(tournament_id):
    db = get_db()
    t = q.get_tournament(db, tournament_id)
    if t is None:
        abort(404)
    uid = g.user["player_id"] if g.user else None
    is_owner = bool(g.user) and t["director_id"] == uid
    games = q.games_for_tournament(db, tournament_id)
    rounds = {}
    for gm in games:
        rounds.setdefault(gm["round_no"], []).append(gm)
    reg = q.get_registration(db, tournament_id, uid) if uid else None
    return render_template(
        "tournament.html", t=t, is_owner=is_owner, rounds=rounds,
        players=q.registered_players(db, tournament_id),
        standings=q.standings(db, tournament_id),
        not_played=q.registered_not_played(db, tournament_id),
        registered=bool(reg and not reg["withdrawn"]),
        unplayed=q.count_unplayed_games(db, tournament_id),
        total_games=len(games),
    )


def _post_action(fn, tournament_id, *args):
    try:
        fn(get_db(), g.user, tournament_id, *args)
    except ActionError as e:
        if e.status == 404:
            abort(404)
        _flash_error(e)
    return redirect(url_for("web.tournament", tournament_id=tournament_id))


@bp.route("/tournaments/<int:tournament_id>/register", methods=["POST"])
@login_required
def register(tournament_id):
    return _post_action(actions.register, tournament_id)


@bp.route("/tournaments/<int:tournament_id>/withdraw", methods=["POST"])
@login_required
def withdraw(tournament_id):
    return _post_action(actions.withdraw, tournament_id)


@bp.route("/tournaments/<int:tournament_id>/start", methods=["POST"])
@login_required
def start(tournament_id):
    try:
        actions.start_tournament(get_db(), g.user, tournament_id)
    except ActionError as e:
        if e.status in (403, 404):
            abort(e.status)
        _flash_error(e)
    return redirect(url_for("web.tournament", tournament_id=tournament_id))


@bp.route("/tournaments/<int:tournament_id>/close", methods=["POST"])
@login_required
def close(tournament_id):
    try:
        actions.close_tournament(get_db(), g.user, tournament_id)
    except ActionError as e:
        if e.status in (403, 404):
            abort(e.status)
        _flash_error(e)
    return redirect(url_for("web.tournament", tournament_id=tournament_id))


RESULT_LABELS = {"1-0": "White wins", "1/2-1/2": "Draw", "0-1": "Black wins"}


@bp.route("/games/<int:game_id>/confirm")
@login_required
def confirm_result(game_id):
    gm = q.get_game_detail(get_db(), game_id)
    if gm is None:
        abort(404)
    if gm["director_id"] != g.user["player_id"]:
        abort(403)
    back = url_for("web.tournament", tournament_id=gm["tournament_id"])
    result = request.args.get("result")
    if result not in RESULT_LABELS:
        flash("Pick a valid result.")
        return redirect(back)
    if gm["status"] != "in_progress":
        flash("tournament is not in progress")
        return redirect(back)
    if gm["result"]:
        flash("result already recorded")
        return redirect(back)
    return render_template("confirm_result.html", gm=gm, result=result,
                           label=RESULT_LABELS[result], back=back)


@bp.route("/games/<int:game_id>/result", methods=["POST"])
@login_required
def result(game_id):
    db = get_db()
    g_row = q.get_game_with_tournament(db, game_id)
    if g_row is None:
        abort(404)
    try:
        actions.record_result(db, g.user, game_id, request.form.get("result"))
    except ActionError as e:
        if e.status == 403:
            abort(403)
        _flash_error(e)
    return redirect(url_for("web.tournament", tournament_id=g_row["tournament_id"]))


@bp.route("/me/games")
@login_required
def my_games():
    return render_template("my_games.html", games=q.my_games(get_db(), g.user["player_id"]))

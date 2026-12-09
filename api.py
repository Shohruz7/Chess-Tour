from flask import Blueprint, g, jsonify, request

import actions
import queries as q
from actions import ActionError
from auth import login_required
from db import get_db

bp = Blueprint("api", __name__, url_prefix="/api")


@bp.errorhandler(ActionError)
def handle_action_error(e):
    return jsonify(error=e.message), e.status


def _rows(rows):
    return [dict(r) for r in rows]


def _tournament_or_404(tournament_id):
    t = q.get_tournament(get_db(), tournament_id)
    if t is None:
        raise ActionError(404, "tournament not found")
    return t


@bp.route("/tournaments", methods=["GET"])
def list_tournaments():
    return jsonify(_rows(q.list_tournaments(get_db(), g.user["player_id"] if g.user else None)))


@bp.route("/tournaments/<int:tournament_id>", methods=["GET"])
def get_tournament(tournament_id):
    data = dict(_tournament_or_404(tournament_id))
    data["players"] = _rows(q.registered_players(get_db(), tournament_id))
    return jsonify(data)


@bp.route("/tournaments/<int:tournament_id>/standings", methods=["GET"])
def standings(tournament_id):
    _tournament_or_404(tournament_id)
    return jsonify(_rows(q.standings(get_db(), tournament_id)))


@bp.route("/tournaments/<int:tournament_id>/games", methods=["GET"])
def games(tournament_id):
    _tournament_or_404(tournament_id)
    return jsonify(_rows(q.games_for_tournament(get_db(), tournament_id)))


@bp.route("/tournaments", methods=["POST"])
@login_required
def create_tournament():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ActionError(400, "JSON body required")
    tid = actions.create_tournament(get_db(), g.user, data.get("name"), data.get("event_date"),
                                    venue_id=data.get("venue_id"), venue_name=data.get("venue_name"),
                                    capacity=data.get("capacity"), address=data.get("address"),
                                    city=data.get("city"))
    return jsonify(dict(q.get_tournament(get_db(), tid))), 201


@bp.route("/tournaments/<int:tournament_id>/register", methods=["POST"])
@login_required
def register(tournament_id):
    actions.register(get_db(), g.user, tournament_id)
    return jsonify(message="registered"), 201


@bp.route("/tournaments/<int:tournament_id>/register", methods=["DELETE"])
@login_required
def withdraw(tournament_id):
    actions.withdraw(get_db(), g.user, tournament_id)
    return jsonify(message="withdrawn")


@bp.route("/tournaments/<int:tournament_id>/start", methods=["POST"])
@login_required
def start(tournament_id):
    n = actions.start_tournament(get_db(), g.user, tournament_id)
    return jsonify(message="started", num_rounds=n)


@bp.route("/tournaments/<int:tournament_id>/close", methods=["POST"])
@login_required
def close(tournament_id):
    actions.close_tournament(get_db(), g.user, tournament_id)
    return jsonify(message="completed")


@bp.route("/games/<int:game_id>/result", methods=["PUT"])
@login_required
def put_result(game_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ActionError(400, "JSON body required")
    actions.record_result(get_db(), g.user, game_id, data.get("result"))
    return jsonify(message="recorded")


@bp.route("/me/games", methods=["GET"])
@login_required
def my_games():
    return jsonify(_rows(q.my_games(get_db(), g.user["player_id"])))

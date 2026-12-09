import os
import secrets

from flask import Flask, jsonify, redirect, render_template, request, url_for
from werkzeug.exceptions import HTTPException, InternalServerError

import auth
import db as database


def create_app():
    app = Flask(__name__)
    # Set SECRET_KEY in the environment (PythonAnywhere WSGI file). Without it, a random key
    # is used, which logs everyone out whenever the server restarts.
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    app.teardown_appcontext(database.close_db)

    import api
    import web
    app.register_blueprint(auth.bp)
    app.register_blueprint(web.bp)
    app.register_blueprint(api.bp)

    def _error_response(e):
        if request.path.startswith("/api/"):
            return jsonify(error=e.description), e.code
        return render_template("error.html", error=e), e.code

    @app.errorhandler(HTTPException)
    def handle_http_error(e):
        return _error_response(e)

    @app.errorhandler(500)
    def handle_server_error(e):
        if not isinstance(e, HTTPException):
            e = InternalServerError()
        return _error_response(e)

    @app.route("/")
    def index():
        return redirect(url_for("web.tournaments"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)

import os

from flask import Flask, redirect, url_for

import auth
import db as database


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
    app.teardown_appcontext(database.close_db)

    import api
    import web
    app.register_blueprint(auth.bp)
    app.register_blueprint(web.bp)
    app.register_blueprint(api.bp)

    @app.route("/")
    def index():
        return redirect(url_for("web.tournaments"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)

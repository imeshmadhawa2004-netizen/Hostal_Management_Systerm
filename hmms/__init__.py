import os
import secrets

import mysql.connector
from flask import Flask, g, redirect, render_template, session, url_for

from config import Config


def create_app(config_object=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if config_object:
        app.config.update(config_object)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    @app.before_request
    def csrf_and_globals():
        if "csrf_token" not in session:
            session["csrf_token"] = secrets.token_urlsafe(32)
        g.csrf_token = session["csrf_token"]

    @app.context_processor
    def utility_processor():
        return {"csrf_token": lambda: g.csrf_token}

    from hmms.auth.routes import auth_bp
    from hmms.student.routes import student_bp
    from hmms.admin.routes import admin_bp
    from hmms.staff.routes import staff_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(staff_bp)

    @app.route("/")
    def index():
        if session.get("user_id"):
            return redirect(url_for(session["role"] + ".dashboard"))
        return redirect(url_for("auth.login"))

    @app.route("/uploads/<path:filename>")
    def uploads(filename):
        if not session.get("user_id"):
            return redirect(url_for("auth.login"))
        from hmms.db import fetch_one
        import os
        from flask import send_from_directory, abort

        role = session["role"]
        if role == "admin":
            row = fetch_one(
                "SELECT id FROM complaints WHERE damage_photo=%s OR completion_photo=%s",
                (filename, filename),
            )
        elif role == "student":
            row = fetch_one(
                "SELECT id FROM complaints WHERE (damage_photo=%s OR completion_photo=%s) AND student_id=%s",
                (filename, filename, session["user_id"]),
            )
        else:
            row = fetch_one(
                "SELECT c.id FROM complaints c JOIN assignments a ON a.complaint_id=c.id "
                "WHERE (c.damage_photo=%s OR c.completion_photo=%s) AND a.staff_id=%s",
                (filename, filename, session["user_id"]),
            )
        if not row:
            abort(403)
        directory = os.path.abspath(os.path.join(app.root_path, "..", "instance", "uploads"))
        return send_from_directory(directory, filename)

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(error):
        app.logger.exception("Unhandled server error")
        return render_template("errors/500.html"), 500

    @app.errorhandler(mysql.connector.Error)
    def database_error(error):
        app.logger.error("MySQL error %s (%s): %s", error.errno, error.sqlstate, error.msg)
        if error.errno == 1045:
            message = (
                "MySQL rejected the configured credentials. Check DB_USER and DB_PASSWORD "
                "in the project .env file and confirm the selected MySQL server."
            )
        elif error.errno in {1049, 1146}:
            message = (
                "The configured database or required table was not found. Import "
                "database/schema.sql into the selected MySQL server."
            )
        else:
            message = (
                "The database is unavailable. Confirm that the selected MySQL service is "
                "running and that DB_HOST and DB_PORT in .env match its listener."
            )
        return render_template("errors/503.html", message=message), 503

    return app

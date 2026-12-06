"""CloudNotes - a small Flask web app built for Module 03:
Cloud Services & Web App Deployment.

Configuration comes ONLY from environment variables (12-factor style),
so no secret is ever committed to the repository.
"""
import logging
import os
import sys
from datetime import datetime, timezone

from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)

    # --- Configuration from environment variables / secrets ---
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL", "sqlite:///cloudnotes.db"  # RDS PostgreSQL URL in the cloud
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["APP_ENV"] = os.environ.get("APP_ENV", "development")
    app.config["MAX_NOTES"] = int(os.environ.get("MAX_NOTES", "200"))  # app-level quota
    app.config["MAX_NOTE_LENGTH"] = int(os.environ.get("MAX_NOTE_LENGTH", "500"))

    # --- Application logging (stdout -> systemd/journald -> CloudWatch) ---
    logging.basicConfig(
        stream=sys.stdout,
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    log = app.logger

    db.init_app(app)

    class Note(db.Model):
        id = db.Column(db.Integer, primary_key=True)
        text = db.Column(db.String(500), nullable=False)
        created_at = db.Column(
            db.DateTime, default=lambda: datetime.now(timezone.utc)
        )

        def to_dict(self):
            return {"id": self.id, "text": self.text,
                    "created_at": self.created_at.isoformat()}

    with app.app_context():
        db.create_all()

    @app.route("/")
    def index():
        notes = Note.query.order_by(Note.id.desc()).all()
        return render_template(
            "index.html", notes=notes, env=app.config["APP_ENV"],
            used=len(notes), quota=app.config["MAX_NOTES"],
        )

    @app.route("/add", methods=["POST"])
    def add():
        text = request.form.get("text", "").strip()
        if not text:
            log.warning("Rejected empty note")
            return redirect(url_for("index"))
        if Note.query.count() >= app.config["MAX_NOTES"]:
            log.warning("Quota reached (%s notes)", app.config["MAX_NOTES"])
            return "Note quota reached", 429
        note = Note(text=text[: app.config["MAX_NOTE_LENGTH"]])
        db.session.add(note)
        db.session.commit()
        log.info("Note created id=%s", note.id)
        return redirect(url_for("index"))

    @app.route("/delete/<int:note_id>", methods=["POST"])
    def delete(note_id):
        note = db.session.get(Note, note_id)
        if note:
            db.session.delete(note)
            db.session.commit()
            log.info("Note deleted id=%s", note_id)
        return redirect(url_for("index"))

    @app.route("/api/notes")
    def api_notes():
        return jsonify([n.to_dict() for n in Note.query.order_by(Note.id.desc())])

    @app.route("/health")
    def health():
        """Used by load balancer / monitoring health checks."""
        try:
            db.session.execute(db.text("SELECT 1"))
            return jsonify(status="ok", env=app.config["APP_ENV"]), 200
        except Exception as exc:  # noqa: BLE001
            log.error("Health check failed: %s", exc)
            return jsonify(status="db_error"), 503

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))

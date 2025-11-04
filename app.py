from flask import Flask, request, render_template, jsonify, Response
from sqlalchemy import create_engine, Column, Integer, String, JSON, func, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from functools import wraps
from datetime import datetime
import os

app = Flask(__name__)

# --------------------
# Configuration
# --------------------
DB_URL = os.environ.get("DB_URL")
ADMIN_USER = os.environ.get("ADMIN_USER")
ADMIN_PASS = os.environ.get("ADMIN_PASS")

engine = create_engine(DB_URL, connect_args={"sslmode": "require"})
Session = sessionmaker(bind=engine)
Base = declarative_base()


# --------------------
# Database Model
# --------------------
class Upload(Base):
    __tablename__ = "uploads"
    id = Column(Integer, primary_key=True)
    data = Column(JSON, nullable=False)  # full uploaded JSON
    creator_user = Column(String(255), nullable=False)  # user who uploaded it
    created_at = Column(
        DateTime(timezone=True), server_default=func.now()
    )  # timestamp when created


# --------------------
# Auth Decorator
# --------------------
def requires_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.authorization
        if not auth or auth.username != ADMIN_USER or auth.password != ADMIN_PASS:
            return Response(
                "Could not verify your access level.\n"
                "You have to login with proper credentials",
                401,
                {"WWW-Authenticate": 'Basic realm="Login Required"'},
            )
        return f(*args, **kwargs)

    return decorated


# --------------------
# Admin Endpoints
# --------------------
@app.route("/admin/init_db", methods=["POST"])
@requires_auth
def init_db():
    Base.metadata.create_all(engine)
    return jsonify({"message": "Database initialized"}), 200


@app.route("/admin/reset_db", methods=["POST"])
@requires_auth
def reset_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return jsonify({"message": "Database reset"}), 200


# --------------------
# Uploads View
# --------------------
@app.route("/leaderboard_view", methods=["GET"])
def leaderboard_view():
    """Renders an HTML leaderboard view, sorted by first upload timestamp."""
    db = Session()

    # All uploads sorted by creation time (oldest first)
    uploads = db.query(Upload).order_by(Upload.created_at.asc()).all()

    leaderboard_data = (
        db.query(Upload.creator_user, func.min(Upload.created_at).label("first_upload"))
        .group_by(Upload.creator_user)
        .order_by(func.min(Upload.created_at).asc())
        .all()
    )

    db.close()

    return render_template(
        "leaderboard.html", uploads=uploads, leaderboard=leaderboard_data
    )


@app.route("/")
def home():
    return "Generic JSON Upload API with Leaderboard is running!"


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)

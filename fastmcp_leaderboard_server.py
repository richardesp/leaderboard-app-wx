import os
import time
from typing import List
from fastmcp import FastMCP
from sqlalchemy import create_engine, Column, Integer, String, JSON, func
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import OperationalError

# --------------------
# Configuration
# --------------------
DB_URL = os.environ.get("DB_URL")
if not DB_URL:
    raise RuntimeError("Missing DB_URL environment variable")

# --------------------
# Database Setup
# --------------------
engine = create_engine(DB_URL, connect_args={"sslmode": "require"})
Session = sessionmaker(bind=engine)
Base = declarative_base()


class Upload(Base):
    __tablename__ = "uploads"
    id = Column(Integer, primary_key=True)
    data = Column(JSON, nullable=False)
    creator_user = Column(String(255), nullable=False)


def ensure_db_ready():
    """Initialize DB"""
    for attempt in range(5):
        try:
            Base.metadata.create_all(engine)
            print("[fastmcp] Database connection ready.")
            return
        except OperationalError:
            print(f"[fastmcp] Database not ready. Retrying ({attempt + 1}/5)...")
            time.sleep(3)
    raise RuntimeError("Database connection failed after 5 retries.")


# --------------------
# FastMCP Setup
# --------------------
mcp = FastMCP(name="leaderboard-fastmcp", version="1.0.0")


# --------------------
# MCP Tools
# --------------------
@mcp.tool(
    name="upload_json",
    description="Upload a fully customized JSON document. It requires a creator_user field",
    tags={"uploads", "json"},
    meta={"version": "1.0"},
)
def upload_json(creator_user: str, data: dict) -> dict:
    """Store an uploaded JSON payload in the database."""
    ensure_db_ready()

    if not creator_user:
        return {"error": "Missing 'creator_user' field"}

    db = Session()
    try:
        upload = Upload(data=data, creator_user=creator_user)
        db.add(upload)
        db.commit()
        print(f"[fastmcp] Uploaded JSON from {creator_user}")
        return {"message": "JSON uploaded successfully", "creator_user": creator_user}
    except Exception as e:
        db.rollback()
        print(f"[fastmcp] Upload failed: {e}")
        return {"error": str(e)}
    finally:
        db.close()


@mcp.tool(
    name="get_leaderboard",
    description="Return a leaderboard summary with each user's total number of uploads and their uploaded JSON data.",
    tags={"leaderboard", "stats", "uploads"},
    meta={"version": "1.1", "enhancement": "includes full uploaded JSON per user"},
)
def get_leaderboard() -> List[dict]:
    """Aggregate uploads per user, including their uploaded JSON documents."""
    ensure_db_ready()
    db = Session()
    try:
        # Get total uploads per user
        results = (
            db.query(Upload.creator_user, func.count(Upload.id).label("uploads"))
            .group_by(Upload.creator_user)
            .order_by(func.count(Upload.id).desc())
            .all()
        )

        # Get the actual uploads
        uploads = db.query(Upload).all()

        # Group JSON uploads by user
        uploads_by_user = {}
        for u in uploads:
            uploads_by_user.setdefault(u.creator_user, []).append(u.data)

        # Build the final leaderboard structure
        leaderboard = []
        for r in results:
            user = r[0]
            total_uploads = r[1]
            user_uploads = uploads_by_user.get(user, [])
            leaderboard.append(
                {
                    "creator_user": user,
                    "uploads": total_uploads,
                    "data": user_uploads,
                }
            )

        print(f"[fastmcp] Leaderboard fetched ({len(leaderboard)} users).")
        for entry in leaderboard:
            print(f"\nUser: {entry['creator_user']} ({entry['uploads']} uploads)")
            for i, item in enumerate(entry["data"], start=1):
                print(f"  [{i}] {item}")

        return leaderboard

    finally:
        db.close()


# --------------------
# Run FastMCP Server
# --------------------
if __name__ == "__main__":
    print("[fastmcp] Starting FastMCP leaderboard server on HTTP port 8000...")
    ensure_db_ready()
    mcp.run(transport="http", host="0.0.0.0", port=8000)

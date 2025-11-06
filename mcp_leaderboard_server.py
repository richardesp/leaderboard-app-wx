import os
import time
import logging
from sqlalchemy import create_engine, Column, Integer, String, JSON, func
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import OperationalError

from fastmcp import FastMCP

logger = logging.getLogger(__name__)

# =========================================================
# Configuration
# =========================================================
DB_URL = os.environ.get("DB_URL")
if not DB_URL:
    raise RuntimeError("Missing DB_URL environment variable")

engine = create_engine(DB_URL, connect_args={"sslmode": "require"})
Session = sessionmaker(bind=engine)
Base = declarative_base()


# =========================================================
# Database Model
# =========================================================
class Upload(Base):
    __tablename__ = "uploads"
    id = Column(Integer, primary_key=True)
    data = Column(JSON, nullable=False)
    creator_user = Column(String(255), nullable=False)


# =========================================================
# Ensure DB Ready
# =========================================================
def ensure_db_ready():
    """Initialize the database and retry on connection errors."""
    for attempt in range(5):
        try:
            Base.metadata.create_all(engine)
            logger.info("[fastmcp] Database connection ready.")
            return
        except OperationalError:
            logger.warning(f"[fastmcp] DB not ready. Retrying ({attempt+1}/5)...")
            time.sleep(3)
    raise RuntimeError("Database connection failed after 5 retries.")


# =========================================================
# FastMCP Setup
# =========================================================
mcp = FastMCP("Leaderboard MCP")


# =========================================================
# MCP Tools
# =========================================================
@mcp.tool
def upload_data(creator_user: str, data: dict) -> dict:
    """Upload a JSON document to the leaderboard database."""
    ensure_db_ready()
    if not creator_user:
        return {"error": "Missing 'creator_user' field"}

    db = Session()
    try:
        upload = Upload(data=data, creator_user=creator_user)
        db.add(upload)
        db.commit()
        logger.info(f"[fastmcp] Uploaded JSON from {creator_user}")
        return {"message": "Upload successful", "creator_user": creator_user}
    except Exception as e:
        db.rollback()
        logger.error(f"[fastmcp] Upload failed: {e}")
        return {"error": str(e)}
    finally:
        db.close()


@mcp.tool
def get_data() -> list[dict]:
    """Return leaderboard summary with each user's total uploads and JSON data."""
    ensure_db_ready()
    db = Session()
    try:
        results = (
            db.query(Upload.creator_user, func.count(Upload.id).label("uploads"))
            .group_by(Upload.creator_user)
            .order_by(func.count(Upload.id).desc())
            .all()
        )

        uploads = db.query(Upload).all()
        uploads_by_user = {}
        for u in uploads:
            uploads_by_user.setdefault(u.creator_user, []).append(u.data)

        leaderboard = [
            {
                "creator_user": r[0],
                "uploads": r[1],
                "data": uploads_by_user.get(r[0], []),
            }
            for r in results
        ]
        logger.info(f"[fastmcp] Leaderboard fetched ({len(leaderboard)} users).")
        return leaderboard
    finally:
        db.close()


# =========================================================
# Run MCP Server
# =========================================================
if __name__ == "__main__":
    ensure_db_ready()
    logger.info("[fastmcp] Starting MCP leaderboard server...")
    mcp.run(transport="streamable-http", host="0.0.0.0", port=8000, path="/mcp")

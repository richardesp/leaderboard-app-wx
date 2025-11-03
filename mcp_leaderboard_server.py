import os
import time

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi_mcp import FastApiMCP, AuthConfig
from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy import create_engine, Column, Integer, String, JSON, func
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import OperationalError
import secrets

import logging

logging.info("Processing request")

logger = logging.getLogger(__name__)

# =========================================================
# Configuration
# =========================================================
DB_URL = os.environ.get("DB_URL")
MCP_SERVER_USER = os.environ.get("MCP_SERVER_USER")
MCP_SERVER_PASSWORD = os.environ.get("MCP_SERVER_PASSWORD")

if not DB_URL:
    raise RuntimeError("Missing DB_URL environment variable")
if not MCP_SERVER_USER or not MCP_SERVER_PASSWORD:
    raise RuntimeError(
        "Missing MCP_SERVER_USER or MCP_SERVER_PASSWORD environment variables"
    )

# =========================================================
# Database Setup
# =========================================================
engine = create_engine(DB_URL, connect_args={"sslmode": "require"})
Session = sessionmaker(bind=engine)
Base = declarative_base()


class Upload(Base):
    __tablename__ = "uploads"
    id = Column(Integer, primary_key=True)
    data = Column(JSON, nullable=False)
    creator_user = Column(String(255), nullable=False)


def ensure_db_ready():
    """Initialize the database and retry on connection errors."""
    for attempt in range(5):
        try:
            Base.metadata.create_all(engine)
            logger.info("[fastapi-mcp] Database connection ready.")
            return
        except OperationalError:
            logger.info(
                f"[fastapi-mcp] Database not ready. Retrying ({attempt + 1}/5)..."
            )
            time.sleep(3)
    raise RuntimeError("Database connection failed after 5 retries.")


# =========================================================
# Authentication (Basic Auth)
# =========================================================
security = HTTPBasic()


def verify_basic_auth(credentials: HTTPBasicCredentials = Depends(security)):
    """Verifies username and password against environment variables."""
    correct_username = secrets.compare_digest(credentials.username, MCP_SERVER_USER)
    correct_password = secrets.compare_digest(credentials.password, MCP_SERVER_PASSWORD)
    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


# =========================================================
# FastAPI + MCP Setup
# =========================================================
app = FastAPI(title="Leaderboard FastAPI MCP")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Wrap FastAPI with MCP layer and attach Basic Auth to all tools
mcp = FastApiMCP(
    app,
    name="Leaderboard MCP",
    auth_config=AuthConfig(dependencies=[Depends(verify_basic_auth)]),
)
mcp.mount()


# =========================================================
# MCP Tools (FastAPI endpoints)
# =========================================================
@app.post("/upload_data")
async def upload_data(creator_user: str, data: dict, _=Depends(verify_basic_auth)):
    """Upload a fully customized JSON document (requires authentication)."""
    ensure_db_ready()

    if not creator_user:
        return {"error": "Missing 'creator_user' field"}

    db = Session()
    try:
        upload = Upload(data=data, creator_user=creator_user)
        db.add(upload)
        db.commit()
        logger.info(f"[fastapi-mcp] Uploaded JSON from {creator_user}")
        return {"message": "JSON uploaded successfully", "creator_user": creator_user}
    except Exception as e:
        db.rollback()
        logger.info(f"[fastapi-mcp] Upload failed: {e}")
        return {"error": str(e)}
    finally:
        db.close()


@app.get("/get_data")
async def get_data():
    """Return a leaderboard summary with each user's total number of uploads and their JSON data."""
    ensure_db_ready()
    db = Session()
    try:
        # Aggregate uploads per user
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

        leaderboard = []
        for r in results:
            leaderboard.append(
                {
                    "creator_user": r[0],
                    "uploads": r[1],
                    "data": uploads_by_user.get(r[0], []),
                }
            )

        logger.info(f"[fastapi-mcp] Leaderboard fetched ({len(leaderboard)} users).")
        for entry in leaderboard:
            logger.info(f"\nUser: {entry['creator_user']} ({entry['uploads']} uploads)")
        return leaderboard
    finally:
        db.close()


# =========================================================
# Run Server
# =========================================================
if __name__ == "__main__":
    import uvicorn

    ensure_db_ready()
    logger.info("[fastapi-mcp] Starting MCP leaderboard server on port 8000...")
    uvicorn.run(app, host="0.0.0.0", port=8000)

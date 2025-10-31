# leaderboard-app-wx

A lightweight Flask + SQLAlchemy web app for uploading generic JSON data, tracking uploaders, and displaying a dynamic leaderboard.  
Includes Docker and [mise](https://mise.jdx.dev/) task automation for easy building and running.

## Features

- Upload any JSON with an associated user (`creator_user`)
- View uploads and leaderboard through a simple web interface
- Admin endpoints for database initialization and reset
- Fully containerized via Docker
- Managed build/run flow with `mise`

## ⚙️ Endpoints

| Method | Endpoint | Description |
|---------|-----------|-------------|
| **POST** | `/uploads` | Upload a JSON payload (must include `creator_user`) |
| **GET** | `/leaderboard` | Returns a JSON leaderboard summary |
| **GET** | `/leaderboard_view` | Renders the HTML leaderboard page |
| **POST** | `/admin/init_db` | Initialize database tables (requires admin auth) |
| **POST** | `/admin/reset_db` | Drop and recreate database tables (requires admin auth) |
| **GET** | `/` | Health check / base route |

## 🧩 Example Usage

### Upload a JSON
```bash
curl -X POST http://localhost:8080/uploads \
  -H "Content-Type: application/json" \
  -d '{
    "creator_user": "alice",
    "project": "demo upload",
    "description": "Sample upload",
    "score": 42
  }'
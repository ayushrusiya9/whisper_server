# Whisper — Backend API

Real-time personal chat backend built with **FastAPI**, **Async SQLAlchemy 2.0**, **PostgreSQL**, **Alembic**, and **WebSockets**.

## Tech Stack

- **Framework:** FastAPI + Uvicorn
- **Database:** PostgreSQL (`asyncpg` + SQLAlchemy 2.0 async)
- **Migrations:** Alembic
- **Auth & Security:** JWT (`PyJWT`) + `bcrypt` password hashing
- **Real-Time:** Native FastAPI WebSockets (`ConnectionManager`)

## Project Structure

```text
backend/
├── alembic/
│   ├── versions/          # Database migration scripts
│   └── env.py             # Async Alembic environment
├── app/
│   ├── core/
│   │   ├── config.py      # Pydantic Settings (.env)
│   │   ├── deps.py        # Auth dependencies (get_current_user)
│   │   └── security.py    # JWT & bcrypt helpers
│   ├── db/
│   │   ├── base.py        # SQLAlchemy DeclarativeBase
│   │   └── session.py     # AsyncEngine & get_db
│   ├── models/            # ORM models (User, Conversation, ConversationMember, Message)
│   ├── schemas/           # Pydantic request/response schemas
│   ├── routers/           # REST API routes (auth, conversations, messages)
│   ├── ws/                # WebSocket ConnectionManager & /ws endpoint
│   └── main.py            # FastAPI app, CORS, and router registration
├── alembic.ini
├── .env.example
└── requirements.txt
```

## Getting Started

### 1. Create Virtual Environment & Install Dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

### 2. Configure Environment

Copy `.env.example` to `.env` and update your PostgreSQL credentials and `SECRET_KEY`:

```env
DATABASE_URL=postgresql+asyncpg://postgres:your_password@localhost:5432/whisper_db
SECRET_KEY=your-long-random-secret-key
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=10080
CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]
```

> **Note:** If your database password contains special characters (e.g., `@`), URL-encode them (e.g., `@` becomes `%40`).

### 3. Run Database Migrations

Make sure the `whisper_db` database exists in PostgreSQL (via pgAdmin or `psql`), then run:

```powershell
.\.venv\Scripts\alembic upgrade head
```

### 4. Start the Server

```powershell
.\.venv\Scripts\uvicorn app.main:app --reload
```

Interactive API docs will be available at `http://127.0.0.1:8000/docs`.

## API Overview

| Method / Protocol | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Health check |
| `POST` | `/api/auth/register` | Register a new user & return JWT |
| `POST` | `/api/auth/login` | Authenticate user & return JWT |
| `GET` | `/api/auth/me` | Get current user profile |
| `GET` | `/api/auth/users` | List other users |
| `GET` | `/api/conversations` | List user's DMs & group chats |
| `POST` | `/api/conversations` | Create a DM or group conversation |
| `POST` | `/api/conversations/{id}/read` | Mark conversation as read |
| `GET` | `/api/conversations/{id}/messages` | Cursor-paginated message history |
| `POST` | `/api/conversations/{id}/messages` | Send message (REST fallback) |
| `WS` | `/ws?token=<jwt>` | Real-time `message`, `typing`, and `ping` events |

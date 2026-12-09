import os
from contextlib import asynccontextmanager
from pathlib import Path

import asyncpg
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

_ROOT = Path(__file__).resolve().parent.parent
if os.environ.get("APP_ENV") == "production":
    load_dotenv(_ROOT / "env.production")
else:
    load_dotenv(_ROOT / ".env")

from app.config import database_url, load_config


class CreateUser(BaseModel):
    email: str
    name: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.pool = await asyncpg.create_pool(
        dsn=database_url(),
        min_size=1,
        max_size=5,
    )
    yield
    await app.state.pool.close()


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "fastapiBackend"}


@app.get("/api/users")
async def list_users(request: Request) -> list[dict]:
    pool = request.app.state.pool
    rows = await pool.fetch(
        "SELECT id, email, name, created_at FROM users ORDER BY id"
    )
    return [dict(r) for r in rows]


@app.get("/api/users/{user_id}")
async def get_user(user_id: int, request: Request) -> dict:
    pool = request.app.state.pool
    row = await pool.fetchrow(
        "SELECT id, email, name, created_at FROM users WHERE id = $1",
        user_id,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Not Found")
    return dict(row)


@app.post("/api/users", status_code=201)
async def create_user(body: CreateUser, request: Request) -> dict:
    if not body.email or not body.name:
        raise HTTPException(status_code=400, detail="email and name required")
    pool = request.app.state.pool
    try:
        row = await pool.fetchrow(
            """
            INSERT INTO users (email, name)
            VALUES ($1, $2)
            RETURNING id, email, name, created_at
            """,
            body.email,
            body.name,
        )
    except asyncpg.exceptions.UniqueViolationError:
        raise HTTPException(status_code=409, detail="Conflict")
    except Exception:
        raise HTTPException(status_code=500, detail="Internal Server Error")
    return dict(row)


def main() -> None:
    import uvicorn

    host, port = load_config()
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()

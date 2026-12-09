# fastapiBackend

Python HTTP API using [FastAPI](https://fastapi.tiangolo.com/) with [asyncpg](https://github.com/MagicStack/asyncpg), served by [Uvicorn](https://www.uvicorn.org/).

## Environment

| Mode | Behavior |
|------|----------|
| **Development** | `APP_ENV` unset or not `production` → loads **`.env`** (copy from `.env.example`). |
| **Production** | `APP_ENV=production` → loads **`env.production`** only. |

`app/main.py` resolves env files from the project root (parent of `app/`).

Connection string: if **`DATABASE_URL`** is set and non-empty, it is used. Otherwise it is built from **`POSTGRES_*`**.

In **Docker Compose**, `APP_ENV=production` and **`DATABASE_URL`** are set; `env.production` is not copied into the image.

## Local development

Apply `sql/schema.sql` to your database, then create a virtual environment and install dependencies:

```bash
python -m venv venv

# Activate
# Linux / macOS
source venv/bin/activate
# Windows (PowerShell)
.\venv\Scripts\Activate.ps1
# Windows (cmd)
venv\Scripts\activate.bat

pip install -r requirements.txt
python -m app.main
```

Default: `http://127.0.0.1:3005`.

## Docker Compose (Postgres + API)

From **this directory**:

```bash
docker compose up --build
```

Postgres host port defaults to **5437** → container `5432`. API: **`http://localhost:3005`**.

## Docker image only

```bash
docker build -t fastapi-backend .
```

## API

- `GET /health`
- `GET /api/users`
- `GET /api/users/{id}`
- `POST /api/users` — JSON `{ "email", "name" }`

## License

MIT — see [LICENSE](LICENSE).

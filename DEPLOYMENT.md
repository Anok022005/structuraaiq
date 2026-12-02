# STRUCTURA — Production Deployment, Backup & Migration Guide

## 1. Environment Configuration
Copy `.env.example` to `.env` and set production values before starting the server:

```env
APP_NAME=Structura
APP_ENV=production
HOST=0.0.0.0
PORT=8000

# Mandatory: Generate a strong 256-bit random secret
JWT_SECRET_KEY=<replace-with-openssl-rand-hex-32>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440

# Optional SMTP for Email OTP
SMTP_HOST=smtp.yourprovider.com
SMTP_PORT=587
SMTP_USER=noreply@yourdomain.com
SMTP_PASSWORD=<app-password>
```

Never commit `.env`, `*.db`, or `uploads/` to source control.

---

## 2. Installation & Startup
```bash
python -m pip install -r requirements.txt
python -m backend.database   # Initializes clean schema (0 demo records)
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --workers 4
```

Behind a reverse proxy (Nginx / Caddy / Cloudflare), terminate TLS (HTTPS) at the proxy and forward traffic to `127.0.0.1:8000`.

---

## 3. Database Backup & Migration Guidance
- **SQLite Backup (Safe Hot Backup)**:
  ```bash
  sqlite3 backend/construction.db ".backup 'backups/construction_$(date +%F).db'"
  ```
- **Uploaded Documents Backup**: Back up `backend/uploads/` alongside `backend/construction.db` on a daily schedule.
- **Migrating to PostgreSQL**: Update `DATABASE_URL` and replace `sqlite3.connect` in `backend/database.py` with `psycopg2` / SQLAlchemy connection pooling when scaling beyond single-node deployments.
- **Schema Evolution**: Run `python -m backend.database` after updates to create any newly added tables non-destructively (`CREATE TABLE IF NOT EXISTS`).

---

## 4. Logging & Monitoring
- Application and API request logs are written to `logs/structura.log` and stdout.
- Healthcheck endpoint for load balancers: `GET /api/health` (returns HTTP 200 `{"status": "healthy"}`).

---

## 5. Verification Commands
Run the automated backend test suite:
```bash
pytest -v tests/test_structura.py
```

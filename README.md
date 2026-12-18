# Nova Bank: Banking Management System

Next.js 15 frontend, FastAPI backend (controllers → services → repositories → models), PostgreSQL, Redis, Nginx, Docker Compose.

> Reference implementation. It does not connect to a real payment network and has not had an external
> security audit. Read [docs/SECURITY.md](docs/SECURITY.md) before using it with real money or real personal data.

## Quick start (Docker)

```bash
./scripts/generate-env.sh      # creates .env files with random secrets and prints the admin password
docker compose up -d --build
```

Open http://localhost:8080. API docs: http://localhost:8080/api/v1/docs.

In development mode, email and SMS are printed to the log, including one-time codes:

```bash
docker compose logs -f worker
```

## First walkthrough

1. Sign in as `admin@example.com` (password printed by the script) and create an employee.
2. Register a customer, verify with the code from the log.
3. Customer: Settings → upload identity document → submit KYC.
4. Employee: Verification → approve KYC.
5. Customer: My accounts → open account. Employee approves it.
6. Deposit, add a beneficiary (employee approves), transfer, apply for cards and loans.

## Local development (without Docker for the app)

Needs Python 3.13, Node 22, PostgreSQL 16, Redis 7. Run `./scripts/generate-env.sh`, then point
`DATABASE_URL` and `REDIS_URL` in `backend/.env` at your servers.

```bash
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload                                   # terminal 1
rq worker --with-scheduler --url "<REDIS_URL>" notifications    # terminal 2
python -m app.worker                                            # terminal 3: scheduled jobs

cd frontend && npm ci && npm run dev                            # terminal 4, http://localhost:3000
```

## Tests

```bash
cd backend
TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/bank_test \
TEST_REDIS_URL=redis://localhost:6379/1 pytest      # WARNING: both are wiped
cd ../frontend && npm run typecheck && npm run build
```

## Documentation

[Architecture](docs/ARCHITECTURE.md) · [Database and ER diagram](docs/DATABASE.md) · [API](docs/API.md) ·
[Environment variables](docs/ENVIRONMENT.md) · [Deployment](docs/DEPLOYMENT.md) ·
[Security and limitations](docs/SECURITY.md) · [Implementation plan](docs/IMPLEMENTATION_PLAN.md)
# banking-system

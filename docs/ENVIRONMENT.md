# Environment variables

Templates: `.env.example`, `backend/.env.example`, `frontend/.env.example`.
Admin → System settings can override the adjustable limits and rates at runtime.

`NEXT_PUBLIC_*` values are built into the JavaScript and visible to everyone. Rebuild after changing them.

## Compose (`.env`)

| Variable | Purpose |
|---|---|
| `HTTP_PORT` | Public port for Nginx |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Database created by the container |
| `REDIS_PASSWORD` | Redis password |

## Application (`backend/.env`)

| Variable | Purpose |
|---|---|
| `APP_NAME` | API title |
| `ENVIRONMENT` | `development` or `production`; production refuses unsafe settings |
| `API_PREFIX` | Base path, keep `/api/v1` with the bundled Nginx config |
| `CORS_ORIGINS` | Comma-separated browser origins |
| `ENABLE_DOCS` | Swagger/ReDoc on or off |
| `TRUST_PROXY_HEADERS` | Take client IP from `X-Real-IP`; only behind your own proxy |
| `TIMEZONE` | Business day for limits and statements |
| `CURRENCY` | Display currency in messages and statements |
| `BANK_NAME`, `BANK_IFSC` | Bank identity; the IFSC decides internal vs external transfers |

## Data stores

| Variable | Purpose |
|---|---|
| `DATABASE_URL`, `REDIS_URL` | Connection strings (Compose overrides both) |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | Connections per API process |

## Security

| Variable | Purpose |
|---|---|
| `JWT_SECRET`, `CSRF_SECRET` | At least 32 random characters |
| `JWT_ALGORITHM` | `HS256` |
| `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` | Token lifetimes |
| `FIELD_ENCRYPTION_KEYS` | Fernet keys, newest first. **Back up**; losing them loses encrypted data |
| `COOKIE_SECURE` | `true` with HTTPS; also enables HSTS |
| `BCRYPT_ROUNDS` | Password hashing cost |
| `MAX_FAILED_LOGINS`, `LOCKOUT_MINUTES` | Lockout policy |
| `OTP_TTL_SECONDS`, `OTP_MAX_ATTEMPTS`, `OTP_LENGTH`, `OTP_MAX_SENDS_PER_HOUR` | One-time codes |
| `RATE_LIMIT_PER_MINUTE`, `AUTH_RATE_LIMIT_PER_MINUTE` | Per-IP limits |
| `UPLOAD_DIR`, `MAX_UPLOAD_BYTES` | Document storage; keep Nginx `client_max_body_size` above the limit |

## Notifications and jobs

| Variable | Purpose |
|---|---|
| `TASKS_EAGER` | Send inline instead of queueing (tests) |
| `QUEUE_NAME` | RQ queue |
| `EMAIL_BACKEND` | `console` or `smtp` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM`, `SMTP_STARTTLS` | SMTP settings |
| `SMS_BACKEND` | `console` or `http` |
| `SMS_API_URL`, `SMS_API_KEY` | SMS gateway |
| `SCHEDULER_INTERVAL_SECONDS` | How often scheduled jobs run |

## Banking policy

| Variable | Purpose |
|---|---|
| `ALLOW_SELF_SERVICE_DEPOSIT` | Demo only: lets customers credit their own account |
| `SIMULATE_EXTERNAL_RAIL` | Demo only: fake settlement and card purchases |
| `DAILY_TRANSFER_LIMIT` | Per account: withdrawals plus transfers |
| `MAX_TRANSACTION_AMOUNT` | Per operation |
| `EXTERNAL_TRANSFER_FEE` | Flat fee |
| `SAVINGS_MIN_BALANCE`, `CURRENT_OVERDRAFT_LIMIT` | Applied when an account is opened |
| `FD_MIN_AMOUNT`, `FD_ANNUAL_RATE` | Fixed deposits |
| `CREDIT_CARD_DEFAULT_LIMIT` | Limit on new credit cards |
| `FRAUD_LARGE_AMOUNT`, `FRAUD_VELOCITY_COUNT`, `FRAUD_VELOCITY_MINUTES` | Alert rules |
| `LOAN_RATE_PERSONAL`, `LOAN_RATE_HOME`, `LOAN_RATE_VEHICLE`, `LOAN_RATE_EDUCATION` | Annual rates, percent |

## First administrator

| Variable | Purpose |
|---|---|
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Used once by `python -m app.seed`; password 12+ characters |

## Frontend (`frontend/.env.local`, `.env.production`)

| Variable | Purpose |
|---|---|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000/api/v1` in development, `/api/v1` behind Nginx |
| `NEXT_PUBLIC_BANK_NAME`, `NEXT_PUBLIC_CURRENCY`, `NEXT_PUBLIC_LOCALE` | Display |
| `NEXT_PUBLIC_HERO_IMAGE_URL`, `NEXT_PUBLIC_ABOUT_IMAGE_URL` | Marketing images |

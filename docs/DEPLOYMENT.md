# Deployment guide (single Linux server)

## 1. Prepare
- Ubuntu 24.04 or similar, 2 vCPU / 4 GB RAM to start, Docker Engine with the Compose plugin.
- A DNS record pointing to the server. Open ports 22, 80 and 443 only.

## 2. Install
```bash
git clone <your-repo> bank && cd bank
./scripts/generate-env.sh
```
Save the printed admin password and copy `FIELD_ENCRYPTION_KEYS` from `backend/.env` into a password manager.

## 3. Production settings (`backend/.env`)
With `ENVIRONMENT=production` the API will not start unless all of these hold:

| Setting | Value |
|---|---|
| `COOKIE_SECURE` | `true` |
| `ALLOW_SELF_SERVICE_DEPOSIT` | `false` |
| `SIMULATE_EXTERNAL_RAIL` | `false` |
| `EMAIL_BACKEND` | `smtp` |
| `SMS_BACKEND` | `http` |

Also set `ENABLE_DOCS=false`, `CORS_ORIGINS=https://your-domain` and your SMTP and SMS credentials.

With the simulations off, customers cannot deposit, send external transfers or use card purchases until you
integrate real providers. For a demo or staging server, keep `ENVIRONMENT=development` and do not use real data.

## 4. TLS
1. Get a certificate (for example `certbot certonly --standalone -d bank.example.com` before starting the stack).
2. Copy `nginx/nginx-tls.example.conf` over `nginx/nginx.conf` and set your domain.
3. In `docker-compose.yml`, under `nginx`, publish `"80:80"` and `"443:443"` and mount `/etc/letsencrypt:/etc/letsencrypt:ro`.
4. Plan renewal (`certbot renew` with a webroot mounted at `/var/www/certbot`, then `docker compose restart nginx`).

## 5. Start and verify
```bash
docker compose up -d --build
docker compose ps
curl https://bank.example.com/api/v1/health      # {"status":"ok"}
```

## 6. Operate
- **Update:** back up, `git pull`, `docker compose up -d --build`. The `migrate` service runs migrations first.
- **Logs:** `docker compose logs -f api worker scheduler`
- **Backup (daily, stored off the server):**
  ```bash
  set -a; . ./.env; set +a
  docker compose exec -T postgres pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB" > bank-$(date +%F).dump
  docker run --rm -v nova-bank_uploads:/u -v "$PWD":/b alpine tar czf /b/uploads-$(date +%F).tgz -C /u .
  ```
- **Restore** into an empty database with `pg_restore`, and test it regularly.
- **Key rotation:** prepend a new key to `FIELD_ENCRYPTION_KEYS`; keep old keys, since existing rows are not re-encrypted.

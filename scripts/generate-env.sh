#!/usr/bin/env bash
# Creates the .env files with fresh random secrets. Never overwrites an existing file.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v openssl >/dev/null || { echo "openssl is required" >&2; exit 1; }
for f in .env backend/.env frontend/.env.local frontend/.env.production; do
  if [ -e "$f" ]; then echo "$f already exists; remove it first" >&2; exit 1; fi
done
umask 077

hex() { openssl rand -hex "$1"; }
pg=$(hex 24); redis=$(hex 24); admin="Nb1-$(hex 8)"
fernet=$(openssl rand -base64 32 | tr '+/' '-_')
port=8080

sed -e "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=$pg|" \
    -e "s|^REDIS_PASSWORD=.*|REDIS_PASSWORD=$redis|" .env.example > .env

sed -e "s|^JWT_SECRET=.*|JWT_SECRET=$(hex 32)|" \
    -e "s|^CSRF_SECRET=.*|CSRF_SECRET=$(hex 32)|" \
    -e "s|^FIELD_ENCRYPTION_KEYS=.*|FIELD_ENCRYPTION_KEYS=$fernet|" \
    -e "s|^ADMIN_PASSWORD=.*|ADMIN_PASSWORD=$admin|" \
    -e "s|^CORS_ORIGINS=.*|CORS_ORIGINS=http://localhost:$port,http://localhost:3000|" \
    -e "s|bank:CHANGE_ME@localhost|bank:$pg@localhost|" \
    -e "s|:CHANGE_ME@localhost:6379|:$redis@localhost:6379|" backend/.env.example > backend/.env

cp frontend/.env.example frontend/.env.local
sed "s|^NEXT_PUBLIC_API_URL=.*|NEXT_PUBLIC_API_URL=/api/v1|" frontend/.env.example > frontend/.env.production
chmod 644 frontend/.env.local frontend/.env.production  # public values only

echo "Created .env, backend/.env, frontend/.env.local, frontend/.env.production"
echo "Admin login: admin@example.com / $admin"

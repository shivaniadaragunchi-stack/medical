#!/usr/bin/env bash
set -euo pipefail

# Run this on a fresh Ubuntu 22.04/24.04 EC2 instance (t3.small or t3.medium, 30GB EBS)
# after uploading/extracting the project into ~/telemed.

sudo apt-get update -y
sudo apt-get install -y ca-certificates curl unzip openssl

if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi

if [ ! -f .env.prod ]; then
  SECRET=$(openssl rand -hex 32)
  PG_PASS=$(openssl rand -hex 16)
  MINIO_PASS=$(openssl rand -hex 16)
  cat > .env.prod <<EOF
APP_ENV=development
SEED_DEMO_DATA=true
SECRET_KEY=${SECRET}
POSTGRES_DB=telemed_db
POSTGRES_USER=telemed_user
POSTGRES_PASSWORD=${PG_PASS}
MINIO_ROOT_USER=telemedminio
MINIO_ROOT_PASSWORD=${MINIO_PASS}
MINIO_BUCKET=telemed-diagnostics
EOF
  echo "Generated .env.prod with fresh random secrets."
fi

sudo docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
sudo docker compose --env-file .env.prod -f docker-compose.prod.yml ps

PUBLIC_IP=$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4 || echo "<EC2_PUBLIC_IP>")
echo ""
echo "Deployment complete!"
echo "Website URL: http://${PUBLIC_IP}/"
echo "API Docs:    http://${PUBLIC_IP}/docs"

#!/bin/bash
set -euo pipefail

dnf update -y
dnf install -y docker
systemctl enable --now docker

mkdir -p /usr/libexec/docker/cli-plugins
curl -sSL "https://github.com/docker/compose/releases/latest/download/docker-compose-linux-x86_64" \
  -o /usr/libexec/docker/cli-plugins/docker-compose
chmod +x /usr/libexec/docker/cli-plugins/docker-compose

mkdir -p /opt/sentinel-grid
echo "${docker_compose_b64}" | base64 -d > /opt/sentinel-grid/docker-compose.prod.yml

DB_PASSWORD=$(aws ssm get-parameter \
  --name "${db_password_parameter}" \
  --with-decryption \
  --region "${aws_region}" \
  --query 'Parameter.Value' \
  --output text)

PUBLIC_IP=$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4)

cat > /opt/sentinel-grid/.env <<EOF
ECR_REGISTRY=${ecr_registry}
DB_PASSWORD=$DB_PASSWORD
CORS_ORIGINS=http://$PUBLIC_IP
EOF
chmod 600 /opt/sentinel-grid/.env

aws ecr get-login-password --region "${aws_region}" \
  | docker login --username AWS --password-stdin "${ecr_registry}"

cd /opt/sentinel-grid
docker compose -f docker-compose.prod.yml pull
docker compose -f docker-compose.prod.yml up -d

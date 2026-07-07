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

# The Elastic IP attaches *after* this instance boots (aws_eip.app depends
# on aws_instance.app, so the reverse -- baking the EIP into user_data --
# would be a circular dependency Terraform can't resolve). At boot time the
# instance metadata's public IP is either absent or a throwaway ephemeral
# address, so CORS_ORIGINS can't be pinned to "the instance's real public
# IP" without a chicken-and-egg problem. This API has no cookie/session
# auth, so allowing all origins carries little risk for a single-host
# public demo -- narrow this if the API ever gains authenticated state.
cat > /opt/sentinel-grid/.env <<EOF
ECR_REGISTRY=${ecr_registry}
DB_PASSWORD=$DB_PASSWORD
CORS_ORIGINS=*
EOF
chmod 600 /opt/sentinel-grid/.env

aws ecr get-login-password --region "${aws_region}" \
  | docker login --username AWS --password-stdin "${ecr_registry}"

cd /opt/sentinel-grid
docker compose -f docker-compose.prod.yml pull
docker compose -f docker-compose.prod.yml up -d

#!/bin/bash
# Deployment script for rubyclaw.tech mailserver
# This script deploys the mailserver to the VPS

set -e

SERVER_IP="${DEPLOY_SERVER_IP:-your-server-ip}"
SERVER_USER="${DEPLOY_SERVER_USER:-root}"
REMOTE_DIR="/opt/mailserver"

echo "=============================================="
echo "RubyClaw Mailserver Deployment"
echo "=============================================="

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if we can connect to the server
log_info "Testing SSH connection to $SERVER_IP..."
if ! ssh -o ConnectTimeout=5 -o StrictHostKeyChecking=no "$SERVER_USER@$SERVER_IP" "echo 'SSH OK'" > /dev/null 2>&1; then
    log_error "Cannot connect to $SERVER_IP via SSH"
    log_info "Make sure your SSH key is added to the server"
    exit 1
fi
log_info "SSH connection successful!"

# Create remote directory and copy files
log_info "Creating remote directory $REMOTE_DIR..."
ssh "$SERVER_USER@$SERVER_IP" "mkdir -p $REMOTE_DIR/config"

log_info "Copying mailserver files to server..."
rsync -avz --progress \
    --exclude='backups' \
    --exclude='config/opendkim' \
    ./ "$SERVER_USER@$SERVER_IP:$REMOTE_DIR/"

# Create .env from example if it doesn't exist
log_info "Setting up environment configuration..."
ssh "$SERVER_USER@$SERVER_IP" "cd $REMOTE_DIR && [ -f .env ] || (cp .env.example .env && echo 'Created .env from template')"

# Check if Traefik network exists
log_info "Checking Traefik network..."
if ! ssh "$SERVER_USER@$SERVER_IP" "docker network ls | grep -q proxy"; then
    log_warn "Traefik 'proxy' network not found!"
    log_warn "Make sure Traefik is deployed first."
    log_warn "The mailserver will not be accessible without Traefik."
fi

# Deploy on server
log_info "Deploying mailserver on remote server..."
ssh "$SERVER_USER@$SERVER_IP" << 'REMOTE_SCRIPT'
cd /opt/mailserver

# Check if .env has been configured
if grep -q "your_secure_password_here" .env 2>/dev/null; then
    echo "WARNING: Default password detected in .env"
    echo "Please edit /opt/mailserver/.env and set secure passwords before starting!"
    exit 1
fi

# Pull latest images
echo "Pulling latest mailserver images..."
docker compose pull

# Start mailserver
echo "Starting mailserver..."
docker compose up -d

# Wait for initialization
echo "Waiting for mailserver to initialize (30s)..."
sleep 30

# Check status
echo "Mailserver status:"
docker compose ps

# Check if mailserver is healthy
if docker inspect --format='{{.State.Health.Status}}' mailserver 2>/dev/null | grep -q "healthy"; then
    echo ""
    echo "✅ Mailserver is healthy and running!"
elif docker inspect --format='{{.State.Status}}' mailserver 2>/dev/null | grep -q "running"; then
    echo ""
    echo "⚠️  Mailserver is running but health check may need more time."
else
    echo ""
    echo "❌ Mailserver may have issues. Check logs with: docker compose logs"
fi

REMOTE_SCRIPT

log_info "Deployment complete!"
echo ""
echo "Next steps:"
echo "1. SSH to server: ssh root@$SERVER_IP"
echo "2. Check status: cd $REMOTE_DIR && docker compose ps"
echo "3. View logs: cd $REMOTE_DIR && docker compose logs -f"
echo "4. Add users: cd $REMOTE_DIR && ./setup.sh add-user user@rubyclaw.tech password"
echo "5. Generate DKIM: cd $REMOTE_DIR && ./setup.sh gen-dkim"
echo ""
echo "DNS Records to add (see DNS_SETUP.md):"
echo "  - A record: mail.rubyclaw.tech -> $SERVER_IP"
echo "  - MX record: rubyclaw.tech -> mail.rubyclaw.tech"
echo "  - SPF, DKIM, DMARC records"
echo ""

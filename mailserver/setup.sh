#!/bin/bash
# Mailserver setup script for rubyclaw.tech
# Usage: ./setup.sh [command]

set -e

MAILSERVER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="$MAILSERVER_DIR/config"
COMPOSE_FILE="$MAILSERVER_DIR/docker-compose.yml"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Create config directory if it doesn't exist
mkdir -p "$CONFIG_DIR"

# Load environment variables if .env exists
if [ -f "$MAILSERVER_DIR/.env" ]; then
    set -a
    source "$MAILSERVER_DIR/.env"
    set +a
fi

cmd_help() {
    cat << EOF
Mailserver Management Script for rubyclaw.tech

Usage: $0 [command] [options]

Commands:
    start           Start the mailserver
    stop            Stop the mailserver
    restart         Restart the mailserver
    status          Check mailserver status
    logs            View mailserver logs
    setup           Initial setup (generate DKIM, create first account)
    add-user        Add a new email account
    del-user        Delete an email account
    list-users      List all email accounts
    add-alias       Add an email alias
    gen-dkim        Generate DKIM keys
    backup          Backup mail data
    update          Update mailserver image

Examples:
    $0 start
    $0 add-user user@rubyclaw.tech mypassword
    $0 gen-dkim

EOF
}

cmd_start() {
    log_info "Starting mailserver..."
    cd "$MAILSERVER_DIR"
    docker compose up -d
    log_info "Mailserver started!"
    log_info "Wait 30 seconds for services to initialize..."
    sleep 5
    cmd_status
}

cmd_stop() {
    log_info "Stopping mailserver..."
    cd "$MAILSERVER_DIR"
    docker compose down
    log_info "Mailserver stopped."
}

cmd_restart() {
    cmd_stop
    sleep 2
    cmd_start
}

cmd_status() {
    log_info "Mailserver status:"
    cd "$MAILSERVER_DIR"
    docker compose ps
    
    echo ""
    log_info "Container health:"
    docker inspect --format='{{.Name}}: {{.State.Status}} (Health: {{.State.Health.Status}})' mailserver 2>/dev/null || docker inspect --format='{{.Name}}: {{.State.Status}}' mailserver
}

cmd_logs() {
    cd "$MAILSERVER_DIR"
    docker compose logs -f
}

cmd_setup() {
    log_info "Running initial mailserver setup..."
    
    # Check if .env exists
    if [ ! -f "$MAILSERVER_DIR/.env" ]; then
        log_warn ".env file not found. Creating from template..."
        cp "$MAILSERVER_DIR/.env.example" "$MAILSERVER_DIR/.env"
        log_warn "Please edit $MAILSERVER_DIR/.env with your settings before continuing."
        exit 1
    fi
    
    # Create required directories
    mkdir -p "$CONFIG_DIR"
    
    # Generate DKIM keys
    cmd_gen_dkim
    
    log_info "Setup complete! Starting mailserver..."
    cmd_start
    
    # Wait for mailserver to be ready
    log_info "Waiting for mailserver to be ready..."
    sleep 10
    
    # Create admin account if specified
    if [ -n "$ADMIN_EMAIL" ] && [ -n "$ADMIN_PASSWORD" ]; then
        log_info "Creating admin account: $ADMIN_EMAIL"
        cmd_add_user "$ADMIN_EMAIL" "$ADMIN_PASSWORD" || true
    fi
    
    log_info "Mailserver is ready!"
    log_info "SMTP: mail.rubyclaw.tech:587 (STARTTLS) or :25"
    log_info "IMAP: mail.rubyclaw.tech:993 (SSL)"
}

cmd_add_user() {
    local email="${1:-}"
    local password="${2:-}"
    
    if [ -z "$email" ] || [ -z "$password" ]; then
        log_error "Usage: $0 add-user <email> <password>"
        exit 1
    fi
    
    log_info "Adding user: $email"
    cd "$MAILSERVER_DIR"
    docker compose exec mailserver setup email add "$email" "$password"
    log_info "User $email created successfully!"
}

cmd_del_user() {
    local email="${1:-}"
    
    if [ -z "$email" ]; then
        log_error "Usage: $0 del-user <email>"
        exit 1
    fi
    
    log_warn "Deleting user: $email"
    cd "$MAILSERVER_DIR"
    docker compose exec mailserver setup email del "$email"
    log_info "User $email deleted."
}

cmd_list_users() {
    log_info "Email accounts:"
    cd "$MAILSERVER_DIR"
    docker compose exec mailserver setup email list
}

cmd_add_alias() {
    local from="${1:-}"
    local to="${2:-}"
    
    if [ -z "$from" ] || [ -z "$to" ]; then
        log_error "Usage: $0 add-alias <from@domain> <to@domain>"
        exit 1
    fi
    
    log_info "Adding alias: $from -> $to"
    cd "$MAILSERVER_DIR"
    docker compose exec mailserver setup alias add "$from" "$to"
    log_info "Alias created!"
}

cmd_gen_dkim() {
    log_info "Generating DKIM keys..."
    cd "$MAILSERVER_DIR"
    docker compose exec mailserver setup config dkim 2048
    log_info "DKIM keys generated in $CONFIG_DIR/opendkim/"
    
    # Show the DKIM record to add to DNS
    if [ -f "$CONFIG_DIR/opendkim/keys/rubyclaw.tech/mail.txt" ]; then
        log_info "Add this DKIM record to your DNS:"
        cat "$CONFIG_DIR/opendkim/keys/rubyclaw.tech/mail.txt"
    fi
}

cmd_backup() {
    local backup_dir="${1:-./backups}"
    local timestamp=$(date +%Y%m%d_%H%M%S)
    local backup_file="mailserver_backup_$timestamp.tar.gz"
    
    mkdir -p "$backup_dir"
    
    log_info "Creating backup: $backup_file"
    cd "$MAILSERVER_DIR"
    
    # Stop mailserver for consistent backup
    docker compose stop mailserver
    
    # Backup volumes and config
    tar -czf "$backup_dir/$backup_file" \
        -C /var/lib/docker/volumes "mailserver_maildata" \
        -C /var/lib/docker/volumes "mailserver_mailstate" \
        -C "$MAILSERVER_DIR" "config"
    
    # Restart mailserver
    docker compose start mailserver
    
    log_info "Backup created: $backup_dir/$backup_file"
}

cmd_update() {
    log_info "Updating mailserver..."
    cd "$MAILSERVER_DIR"
    docker compose pull
    docker compose up -d
    log_info "Mailserver updated!"
}

# Main command dispatcher
case "${1:-help}" in
    start)
        cmd_start
        ;;
    stop)
        cmd_stop
        ;;
    restart)
        cmd_restart
        ;;
    status)
        cmd_status
        ;;
    logs)
        cmd_logs
        ;;
    setup)
        cmd_setup
        ;;
    add-user)
        shift
        cmd_add_user "$@"
        ;;
    del-user)
        shift
        cmd_del_user "$@"
        ;;
    list-users)
        cmd_list_users
        ;;
    add-alias)
        shift
        cmd_add_alias "$@"
        ;;
    gen-dkim|dkim)
        cmd_gen_dkim
        ;;
    backup)
        shift
        cmd_backup "$@"
        ;;
    update)
        cmd_update
        ;;
    help|--help|-h)
        cmd_help
        ;;
    *)
        log_error "Unknown command: $1"
        cmd_help
        exit 1
        ;;
esac

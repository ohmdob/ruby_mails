# ruby_mails

Self-hosted email system with web UI, IMAP-to-Supabase sync, and Docker Mailserver.

## Architecture

```
ruby_mails/
├── web/          # Next.js web mail client
├── mailserver/   # Docker Mailserver (Postfix + Dovecot)
└── sync/         # Standalone Python IMAP-to-Supabase sync
```

- **web/** — Next.js app that displays emails from Supabase, sends mail via SMTP, and triggers sync via API
- **mailserver/** — docker-mailserver with Traefik integration, DKIM/SPF/DMARC support
- **sync/** — Python script that syncs IMAP mailbox into Supabase `ruby_mails_tb` table

## Prerequisites

- Docker & Docker Compose
- A Supabase instance (self-hosted or cloud)
- A domain with DNS configured (see `mailserver/DNS_SETUP.md`)

## Quick Start

1. **Clone and configure:**
   ```bash
   git clone <repo-url> ruby_mails
   cd ruby_mails
   cp .env.example .env
   # Edit .env with your actual credentials
   ```

2. **Set up the database:**
   Create the `ruby_mails_tb` table in Supabase using the schema in your Supabase dashboard.

3. **Start the web app:**
   ```bash
   cd web
   docker compose up -d
   ```

4. **Deploy the mail server:**
   ```bash
   cd mailserver
   export DEPLOY_SERVER_IP=your-server-ip
   ./deploy.sh
   ```

5. **Run a manual sync:**
   ```bash
   cd sync
   pip install -r requirements.txt
   python sync_mails.py --email user@yourdomain.com --password "$IMAP_PASSWORD"
   ```

## Environment Variables

See `.env.example` for the full list. Key variables:

| Variable | Used By | Description |
|----------|---------|-------------|
| `NEXT_PUBLIC_SUPABASE_URL` | web | Supabase instance URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | web | Supabase anonymous key |
| `SUPABASE_SERVICE_KEY` | web, sync | Supabase service role key |
| `IMAP_EMAIL` | web | Email account for IMAP sync |
| `IMAP_PASSWORD` | web, sync | IMAP account password |
| `SMTP_HOST` | web | SMTP server hostname |
| `SMTP_USER` | web | SMTP auth username |
| `SMTP_PASS` | web | SMTP auth password |
| `MAIL_API_KEY` | web | API key for the send-email endpoint |

## License

MIT

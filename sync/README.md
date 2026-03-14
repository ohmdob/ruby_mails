# Mail Sync for rubyclaw.tech

Sync emails from the mailserver IMAP to Supabase `ruby_mails_tb` table.

## Setup

1. Install dependencies:
```bash
cd mail-sync
pip install -r requirements.txt
```

2. Set environment variables (required):
```bash
export SUPABASE_URL="https://your-supabase-instance.example.com"
export SUPABASE_SERVICE_KEY="your-service-key"
export IMAP_PASSWORD="your-imap-password"
```

## Usage

### Sync all folders
```bash
python sync_mails.py --email ruby@rubyclaw.tech --password "$IMAP_PASSWORD"
```

### Sync specific folder
```bash
python sync_mails.py --email ruby@rubyclaw.tech --password "$IMAP_PASSWORD" --folder inbox
```

### Sync since specific date
```bash
python sync_mails.py --email ruby@rubyclaw.tech --password "$IMAP_PASSWORD" --since 2026-03-01
```

### Sync all folders (including trash, spam)
```bash
python sync_mails.py --email ruby@rubyclaw.tech --password "$IMAP_PASSWORD" --all-folders
```

## Available Folders

- `inbox` - Inbox
- `sent` - Sent items
- `drafts` - Drafts
- `trash` - Trash/Deleted
- `spam` - Junk/Spam
- `archive` - Archive

## How It Works

1. Connects to IMAP server (mail.rubyclaw.tech:993)
2. Fetches emails from specified folder(s)
3. Parses email content (text, HTML, attachments metadata)
4. Generates thread IDs for conversation grouping
5. Deduplicates using Message-ID
6. Stores in Supabase `ruby_mails_tb` table

## Features

- ✅ Full-text search ready (tsvector index on subject + body)
- ✅ Thread/conversation grouping
- ✅ Attachment metadata extraction
- ✅ Read/starred status sync
- ✅ Deduplication (skips already synced emails)
- ✅ RLS protected (users only see their own emails)

## Query Examples (Supabase)

```javascript
// Get inbox emails
const { data } = await supabase
  .from('ruby_mails_tb')
  .select('*')
  .eq('account_email', 'ruby@rubyclaw.tech')
  .eq('folder', 'inbox')
  .order('received_at', { ascending: false })
  .limit(50);

// Search emails
const { data } = await supabase
  .from('ruby_mails_tb')
  .select('*')
  .eq('account_email', 'ruby@rubyclaw.tech')
  .textSearch('subject', 'meeting');

// Get unread count
const { data } = await supabase
  .from('ruby_mails_unread_count')
  .select('*')
  .eq('account_email', 'ruby@rubyclaw.tech');

// Get thread messages
const { data } = await supabase
  .from('ruby_mails_tb')
  .select('*')
  .eq('thread_id', 'thread-id-here')
  .order('sent_at', { ascending: true });
```

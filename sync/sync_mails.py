#!/usr/bin/env python3
"""
Mail Sync Script for rubyclaw.tech
Syncs emails from IMAP server to Supabase ruby_mails_tb table

Usage:
    python sync_mails.py --email ruby@rubyclaw.tech --password 'password'
    python sync_mails.py --email ruby@rubyclaw.tech --password 'password' --folder inbox
    python sync_mails.py --email ruby@rubyclaw.tech --password 'password' --since 2026-03-01
"""

import argparse
import email
import hashlib
import imaplib
import json
import os
import re
from datetime import datetime, timedelta
from email.header import decode_header
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional

from supabase import create_client, Client


# Configuration
IMAP_SERVER = os.getenv("IMAP_SERVER", "mail.rubyclaw.tech")
IMAP_PORT = int(os.getenv("IMAP_PORT", "993"))
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
    print("Error: SUPABASE_URL and SUPABASE_SERVICE_KEY environment variables are required")
    exit(1)


def decode_str(s: Optional[str]) -> str:
    """Decode email header string."""
    if not s:
        return ""
    decoded_parts = decode_header(s)
    result = ""
    for part, charset in decoded_parts:
        if isinstance(part, bytes):
            result += part.decode(charset or "utf-8", errors="ignore")
        else:
            result += part
    return result


def get_email_body(msg: email.message.Message) -> tuple:
    """Extract text and HTML body from email."""
    text_body = ""
    html_body = ""
    attachments = []
    
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition", ""))
            
            # Handle attachments
            if "attachment" in content_disposition:
                filename = part.get_filename()
                if filename:
                    attachments.append({
                        "filename": decode_str(filename),
                        "content_type": content_type,
                        "size": len(part.get_payload(decode=True) or b""),
                    })
                continue
            
            # Handle body
            try:
                payload = part.get_payload(decode=True)
                if payload:
                    charset = part.get_content_charset() or "utf-8"
                    content = payload.decode(charset, errors="ignore")
                    
                    if content_type == "text/plain":
                        text_body += content
                    elif content_type == "text/html":
                        html_body += content
            except Exception:
                pass
    else:
        content_type = msg.get_content_type()
        try:
            payload = msg.get_payload(decode=True)
            if payload:
                charset = msg.get_content_charset() or "utf-8"
                content = payload.decode(charset, errors="ignore")
                
                if content_type == "text/plain":
                    text_body = content
                elif content_type == "text/html":
                    html_body = content
        except Exception:
            pass
    
    return text_body, html_body, attachments


def parse_email_addresses(addr_str: str) -> List[Dict[str, str]]:
    """Parse email addresses from header."""
    if not addr_str:
        return []
    
    addresses = []
    
    # Split multiple addresses by comma, but be careful of quoted commas
    # Use email.utils.parseaddr for proper parsing
    from email.utils import parseaddr, getaddresses
    
    # getaddresses handles multiple addresses properly
    parsed_list = getaddresses([addr_str])
    
    for name, email_addr in parsed_list:
        name = decode_str(name.strip())
        email_addr = email_addr.strip().lower()
        # Validate it looks like an email
        if email_addr and '@' in email_addr:
            addresses.append({
                "name": name,
                "email": email_addr
            })
    
    return addresses


def generate_thread_id(subject: str, from_email: str, to_emails: List[Dict]) -> str:
    """Generate a thread ID based on subject and participants."""
    # Normalize subject (remove Re: and Fwd: prefixes)
    normalized_subject = re.sub(r'^(re|fwd|fw):\s*', '', subject, flags=re.IGNORECASE).strip()
    
    # Create participants list
    participants = [from_email.lower()]
    for addr in to_emails:
        participants.append(addr["email"].lower())
    participants.sort()
    
    # Generate hash
    thread_key = f"{normalized_subject}:{','.join(participants)}"
    return hashlib.sha256(thread_key.encode()).hexdigest()[:32]


def parse_email(msg: email.message.Message, account_email: str, internal_date: Optional[datetime] = None) -> Dict[str, Any]:
    """Parse email message into dictionary."""
    # Get headers
    message_id = msg.get("Message-ID", "")
    subject = decode_str(msg.get("Subject", ""))
    from_addr = decode_str(msg.get("From", ""))
    to_addr = decode_str(msg.get("To", ""))
    cc_addr = decode_str(msg.get("Cc", ""))
    bcc_addr = decode_str(msg.get("Bcc", ""))
    reply_to = decode_str(msg.get("Reply-To", ""))
    date_str = msg.get("Date", "")
    
    # Parse addresses
    from_parsed = parse_email_addresses(from_addr)
    to_parsed = parse_email_addresses(to_addr)
    cc_parsed = parse_email_addresses(cc_addr)
    bcc_parsed = parse_email_addresses(bcc_addr)
    reply_to_parsed = parse_email_addresses(reply_to)
    
    # Get bodies
    text_body, html_body, attachments = get_email_body(msg)
    
    # Parse sent date from headers
    sent_at = None
    try:
        if date_str:
            sent_at = parsedate_to_datetime(date_str)
    except Exception:
        pass
    
    # Use internal_date (when server received) as received_at
    # If not provided, fallback to current time
    received_at = internal_date if internal_date else datetime.now()
    
    # Generate thread ID
    thread_id = None
    if subject and from_parsed:
        thread_id = generate_thread_id(subject, from_parsed[0]["email"], to_parsed)
    
    # Calculate size
    size_bytes = len(msg.as_bytes())
    
    # Extract headers as JSON
    headers = {}
    for key in ["X-Priority", "X-Mailer", "User-Agent", "X-Spam-Status", "X-Spam-Score"]:
        value = msg.get(key)
        if value:
            headers[key] = value
    
    return {
        "account_email": account_email.lower(),
        "message_id": message_id.strip("<>") if message_id else None,
        "thread_id": thread_id,
        "from_email": from_parsed[0]["email"] if from_parsed else "",
        "from_name": from_parsed[0]["name"] if from_parsed else "",
        "to_emails": to_parsed,  # Pass as Python list, not JSON string
        "cc_emails": cc_parsed,
        "bcc_emails": bcc_parsed,
        "reply_to": reply_to_parsed if reply_to_parsed else None,
        "subject": subject,
        "body_text": text_body,
        "body_html": html_body,
        "folder": "inbox",  # Will be set based on folder being synced
        "is_read": False,
        "is_starred": False,
        "is_important": False,
        "attachments": attachments,  # Pass as Python list
        "size_bytes": size_bytes,
        "headers": headers if headers else None,
        "sent_at": sent_at.isoformat() if sent_at else None,
        "received_at": received_at.isoformat(),
        "sync_status": "pending",
    }


class MailSync:
    def __init__(self, email: str, password: str):
        self.email = email
        self.password = password
        self.imap: Optional[imaplib.IMAP4_SSL] = None
        self.supabase: Client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
    
    def connect_imap(self) -> bool:
        """Connect to IMAP server."""
        try:
            self.imap = imaplib.IMAP4_SSL(IMAP_SERVER, IMAP_PORT)
            self.imap.login(self.email, self.password)
            print(f"✓ Connected to IMAP as {self.email}")
            return True
        except Exception as e:
            print(f"✗ IMAP connection failed: {e}")
            return False
    
    def disconnect(self):
        """Disconnect from IMAP."""
        if self.imap:
            try:
                self.imap.close()
                self.imap.logout()
            except Exception:
                pass
    
    def get_existing_message_ids(self, folder: str) -> set:
        """Get list of already synced message IDs in current folder."""
        try:
            result = self.supabase.table("ruby_mails_tb") \
                .select("message_id") \
                .eq("account_email", self.email) \
                .eq("folder", folder) \
                .execute()
            
            return {row["message_id"] for row in result.data if row["message_id"]}
        except Exception as e:
            print(f"Warning: Could not fetch existing messages: {e}")
            return set()
    
    def get_all_existing_messages(self) -> dict:
        """Get all existing messages with their IDs and folders."""
        try:
            result = self.supabase.table("ruby_mails_tb") \
                .select("id, message_id, folder") \
                .eq("account_email", self.email) \
                .execute()
            
            # Return dict: message_id -> {id, folder}
            return {
                row["message_id"]: {"id": row["id"], "folder": row["folder"]}
                for row in result.data if row["message_id"]
            }
        except Exception as e:
            print(f"Warning: Could not fetch all messages: {e}")
            return {}
    
    def sync_folder(self, folder: str = "inbox", since: Optional[datetime] = None) -> int:
        """Sync emails from a folder to Supabase."""
        if not self.imap:
            return 0
        
        # Select folder
        folder_map = {
            "inbox": "INBOX",
            "sent": "Sent",
            "drafts": "Drafts",
            "trash": "Trash",
            "spam": "Junk",
            "archive": "Archive",
        }
        imap_folder = folder_map.get(folder, folder.upper())
        
        status, _ = self.imap.select(imap_folder)
        if status != "OK":
            print(f"✗ Could not select folder: {imap_folder}")
            return 0
        
        print(f"\nSyncing folder: {folder} ({imap_folder})")
        
        # Build search criteria
        search_criteria = ["ALL"]
        if since:
            date_str = since.strftime("%d-%b-%Y")
            search_criteria = ["SINCE", date_str]
        
        # Search for messages
        status, messages = self.imap.search(None, *search_criteria)
        if status != "OK":
            print(f"✗ Search failed")
            return 0
        
        message_nums = messages[0].split()
        print(f"  Found {len(message_nums)} messages")
        
        # Get all existing messages across all folders
        all_existing = self.get_all_existing_messages()
        existing_ids_in_folder = self.get_existing_message_ids(folder)
        print(f"  Already synced in this folder: {len(existing_ids_in_folder)}")
        print(f"  Total in DB: {len(all_existing)}")
        
        # Track which message_ids we see in this folder
        seen_message_ids = set()
        
        # Fetch and sync each message
        synced_count = 0
        updated_count = 0
        skipped_count = 0
        error_count = 0
        
        for num in message_nums:
            try:
                # Fetch message with INTERNALDATE (when server received it)
                status, msg_data = self.imap.fetch(num, "(RFC822 INTERNALDATE)")
                if status != "OK":
                    continue
                
                # Parse response to extract INTERNALDATE
                raw_email = None
                internal_date = None
                
                for part in msg_data:
                    if isinstance(part, tuple):
                        # part[0] contains metadata like b'1 (INTERNALDATE "13-Mar-2026 05:37:23 +0000")'
                        # part[1] contains the actual email content
                        raw_email = part[1]
                        
                        # Extract INTERNALDATE from the metadata
                        metadata = part[0].decode() if isinstance(part[0], bytes) else part[0]
                        import re
                        date_match = re.search(r'INTERNALDATE "([^"]+)"', metadata)
                        if date_match:
                            date_str = date_match.group(1)
                            try:
                                # Parse IMAP date format: "13-Mar-2026 05:37:23 +0000"
                                internal_date = datetime.strptime(date_str, "%d-%b-%Y %H:%M:%S %z")
                            except ValueError:
                                pass
                
                if not raw_email:
                    continue
                
                msg = email.message_from_bytes(raw_email)
                
                message_id = msg.get("Message-ID", "").strip("<>")
                if not message_id:
                    continue
                    
                seen_message_ids.add(message_id)
                
                # Check \Seen flag
                status, flags_data = self.imap.fetch(num, "(FLAGS)")
                is_read = False
                is_starred = False
                if status == "OK" and flags_data:
                    flags_str = str(flags_data[0])
                    is_read = "\\Seen" in flags_str
                    is_starred = "\\Flagged" in flags_str
                
                # Check if already exists in this folder
                if message_id in existing_ids_in_folder:
                    # Update read/starred status if changed
                    skipped_count += 1
                    continue
                
                # Check if exists in another folder (moved email)
                if message_id in all_existing:
                    old_folder = all_existing[message_id]["folder"]
                    email_id = all_existing[message_id]["id"]
                    
                    # Update folder and status
                    update_data = {
                        "folder": folder,
                        "is_read": is_read,
                        "is_starred": is_starred,
                        "last_sync_at": datetime.now().isoformat()
                    }
                    
                    result = self.supabase.table("ruby_mails_tb") \
                        .update(update_data) \
                        .eq("id", email_id) \
                        .execute()
                    
                    if result.data:
                        updated_count += 1
                        print(f"  ✓ Moved: {message_id[:30]}... {old_folder} -> {folder}")
                    continue
                
                # New email - parse and insert with internal_date
                email_data = parse_email(msg, self.email, internal_date)
                email_data["folder"] = folder
                email_data["is_read"] = is_read
                email_data["is_starred"] = is_starred
                email_data["sync_status"] = "synced"
                email_data["last_sync_at"] = datetime.now().isoformat()
                
                # Insert to Supabase
                result = self.supabase.table("ruby_mails_tb").insert(email_data).execute()
                
                if result.data:
                    synced_count += 1
                    print(f"  ✓ Synced: {email_data['subject'][:50]}... (received: {internal_date})")
                else:
                    error_count += 1
                    
            except Exception as e:
                error_count += 1
                print(f"  ✗ Error syncing message {num}: {e}")
        
        print(f"\n  Summary: {synced_count} synced, {updated_count} moved, {skipped_count} skipped, {error_count} errors")
        return synced_count + updated_count
    
    def sync_all(self, since: Optional[datetime] = None, folders: Optional[List[str]] = None):
        """Sync all folders."""
        folders = folders or ["inbox", "sent", "drafts", "trash", "spam"]
        
        # Track all message_ids seen across all folders
        all_seen_message_ids = set()
        total_synced = 0
        total_updated = 0
        
        for folder in folders:
            synced, updated, seen_ids = self.sync_folder_with_tracking(folder, since)
            total_synced += synced
            total_updated += updated
            all_seen_message_ids.update(seen_ids)
        
        # Delete emails from DB that no longer exist in any IMAP folder
        deleted_count = self.delete_missing_emails(all_seen_message_ids)
        
        print(f"\n{'='*50}")
        print(f"Total synced: {total_synced} emails")
        print(f"Total moved: {total_updated} emails")
        print(f"Total deleted: {deleted_count} emails")
        print(f"{'='*50}")
    
    def sync_folder_with_tracking(self, folder: str = "inbox", since: Optional[datetime] = None) -> tuple:
        """Sync emails from a folder and return seen message IDs."""
        if not self.imap:
            return 0, 0, set()
        
        # Select folder
        folder_map = {
            "inbox": "INBOX",
            "sent": "Sent",
            "drafts": "Drafts",
            "trash": "Trash",
            "spam": "Junk",
            "archive": "Archive",
        }
        imap_folder = folder_map.get(folder, folder.upper())
        
        status, _ = self.imap.select(imap_folder)
        if status != "OK":
            print(f"✗ Could not select folder: {imap_folder}")
            return 0, 0, set()
        
        print(f"\nSyncing folder: {folder} ({imap_folder})")
        
        # Build search criteria
        search_criteria = ["ALL"]
        if since:
            date_str = since.strftime("%d-%b-%Y")
            search_criteria = ["SINCE", date_str]
        
        # Search for messages
        status, messages = self.imap.search(None, *search_criteria)
        if status != "OK":
            print(f"✗ Search failed")
            return 0, 0, set()
        
        message_nums = messages[0].split()
        print(f"  Found {len(message_nums)} messages")
        
        # Get all existing messages across all folders
        all_existing = self.get_all_existing_messages()
        existing_ids_in_folder = self.get_existing_message_ids(folder)
        print(f"  Already synced in this folder: {len(existing_ids_in_folder)}")
        print(f"  Total in DB: {len(all_existing)}")
        
        # Track which message_ids we see in this folder
        seen_message_ids = set()
        
        # Fetch and sync each message
        synced_count = 0
        updated_count = 0
        skipped_count = 0
        error_count = 0
        
        for num in message_nums:
            try:
                # Fetch message with INTERNALDATE (when server received it)
                status, msg_data = self.imap.fetch(num, "(RFC822 INTERNALDATE)")
                if status != "OK":
                    continue
                
                # Parse response to extract INTERNALDATE
                raw_email = None
                internal_date = None
                
                for part in msg_data:
                    if isinstance(part, tuple):
                        raw_email = part[1]
                        
                        # Extract INTERNALDATE from the metadata
                        metadata = part[0].decode() if isinstance(part[0], bytes) else part[0]
                        import re
                        date_match = re.search(r'INTERNALDATE "([^"]+)"', metadata)
                        if date_match:
                            date_str = date_match.group(1)
                            try:
                                internal_date = datetime.strptime(date_str, "%d-%b-%Y %H:%M:%S %z")
                            except ValueError:
                                pass
                
                if not raw_email:
                    continue
                
                msg = email.message_from_bytes(raw_email)
                
                message_id = msg.get("Message-ID", "").strip("<>")
                if not message_id:
                    continue
                    
                seen_message_ids.add(message_id)
                
                # Check \Seen flag
                status, flags_data = self.imap.fetch(num, "(FLAGS)")
                is_read = False
                is_starred = False
                if status == "OK" and flags_data:
                    flags_str = str(flags_data[0])
                    is_read = "\\Seen" in flags_str
                    is_starred = "\\Flagged" in flags_str
                
                # Check if already exists in this folder
                if message_id in existing_ids_in_folder:
                    skipped_count += 1
                    continue
                
                # Check if exists in another folder (moved email)
                if message_id in all_existing:
                    old_folder = all_existing[message_id]["folder"]
                    email_id = all_existing[message_id]["id"]
                    
                    # Update folder and status
                    update_data = {
                        "folder": folder,
                        "is_read": is_read,
                        "is_starred": is_starred,
                        "last_sync_at": datetime.now().isoformat()
                    }
                    
                    result = self.supabase.table("ruby_mails_tb") \
                        .update(update_data) \
                        .eq("id", email_id) \
                        .execute()
                    
                    if result.data:
                        updated_count += 1
                        print(f"  ✓ Moved: {message_id[:30]}... {old_folder} -> {folder}")
                    continue
                
                # New email - parse and insert with internal_date
                email_data = parse_email(msg, self.email, internal_date)
                email_data["folder"] = folder
                email_data["is_read"] = is_read
                email_data["is_starred"] = is_starred
                email_data["sync_status"] = "synced"
                email_data["last_sync_at"] = datetime.now().isoformat()
                
                # Insert to Supabase
                result = self.supabase.table("ruby_mails_tb").insert(email_data).execute()
                
                if result.data:
                    synced_count += 1
                    print(f"  ✓ Synced: {email_data['subject'][:50]}... (received: {internal_date})")
                else:
                    error_count += 1
                    
            except Exception as e:
                error_count += 1
                print(f"  ✗ Error syncing message {num}: {e}")
        
        print(f"\n  Summary: {synced_count} synced, {updated_count} moved, {skipped_count} skipped, {error_count} errors")
        return synced_count, updated_count, seen_message_ids
    
    def delete_missing_emails(self, seen_message_ids: set) -> int:
        """Delete emails from DB that no longer exist in any IMAP folder."""
        try:
            # Get all emails in DB for this account
            result = self.supabase.table("ruby_mails_tb") \
                .select("id, message_id, subject") \
                .eq("account_email", self.email) \
                .execute()
            
            if not result.data:
                return 0
            
            deleted_count = 0
            for email in result.data:
                db_message_id = email.get("message_id")
                if db_message_id and db_message_id not in seen_message_ids:
                    # Delete this email from DB
                    delete_result = self.supabase.table("ruby_mails_tb") \
                        .delete() \
                        .eq("id", email["id"]) \
                        .execute()
                    
                    if delete_result.data:
                        deleted_count += 1
                        subject = email.get("subject", "(no subject)")[:40]
                        print(f"  ✗ Deleted: {subject}... (no longer in IMAP)")
            
            if deleted_count > 0:
                print(f"\n  Deleted {deleted_count} emails that no longer exist in IMAP")
            
            return deleted_count
        except Exception as e:
            print(f"  ✗ Error deleting missing emails: {e}")
            return 0


def main():
    parser = argparse.ArgumentParser(description="Sync emails from IMAP to Supabase")
    parser.add_argument("--email", required=True, help="Email address")
    parser.add_argument("--password", required=True, help="Email password")
    parser.add_argument("--folder", help="Specific folder to sync (default: all)")
    parser.add_argument("--since", help="Sync emails since date (YYYY-MM-DD)")
    parser.add_argument("--all-folders", action="store_true", help="Sync all folders")
    
    args = parser.parse_args()
    
    # Parse since date
    since_date = None
    if args.since:
        since_date = datetime.strptime(args.since, "%Y-%m-%d")
    
    # Initialize sync
    sync = MailSync(args.email, args.password)
    
    if not sync.connect_imap():
        return 1
    
    try:
        if args.folder:
            sync.sync_folder(args.folder, since_date)
        else:
            folders = ["inbox", "sent"] if not args.all_folders else None
            sync.sync_all(since_date, folders)
    finally:
        sync.disconnect()
    
    return 0


if __name__ == "__main__":
    exit(main())

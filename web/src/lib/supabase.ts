import { createClient } from '@supabase/supabase-js'

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL!
const supabaseKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!

export const supabase = createClient(supabaseUrl, supabaseKey, {
  auth: {
    persistSession: false,
  },
})

export type RubyMail = {
  id: string
  account_email: string
  message_id: string | null
  thread_id: string | null
  from_email: string
  from_name: string | null
  to_emails: { name: string; email: string }[]
  cc_emails: { name: string; email: string }[]
  bcc_emails: { name: string; email: string }[]
  reply_to: { name: string; email: string }[] | null
  subject: string | null
  body_text: string | null
  body_html: string | null
  preview: string | null
  folder: 'inbox' | 'sent' | 'drafts' | 'trash' | 'spam' | 'archive'
  is_read: boolean
  is_starred: boolean
  is_important: boolean
  attachments: { filename: string; content_type: string; size: number }[]
  has_attachments: boolean
  size_bytes: number | null
  headers: Record<string, string> | null
  sent_at: string | null
  received_at: string
  created_at: string
  updated_at: string
  sync_status: 'pending' | 'synced' | 'error' | 'deleted'
  sync_error: string | null
  last_sync_at: string | null
}

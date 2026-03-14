import nodemailer from 'nodemailer';
import { NextRequest, NextResponse } from 'next/server';

const API_KEY = process.env.MAIL_API_KEY;

const transporter = nodemailer.createTransport({
  host: process.env.SMTP_HOST || 'localhost',
  port: parseInt(process.env.SMTP_PORT || '587'),
  secure: false,
  auth: {
    user: process.env.SMTP_USER!,
    pass: process.env.SMTP_PASS!,
  },
  tls: { rejectUnauthorized: false },
});

export async function POST(req: NextRequest) {
  // Auth
  const auth = req.headers.get('authorization');
  if (!API_KEY || auth !== `Bearer ${API_KEY}`) {
    return NextResponse.json({ success: false, error: 'Unauthorized' }, { status: 401 });
  }

  // Parse body
  let body;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ success: false, error: 'Invalid JSON' }, { status: 400 });
  }

  const { to, subject, html, from_name } = body;
  if (!to || !subject || !html) {
    return NextResponse.json({ success: false, error: 'Missing required fields' }, { status: 400 });
  }

  // Send
  try {
    const fromEmail = process.env.SMTP_FROM_EMAIL || process.env.SMTP_USER!;
    const from = from_name
      ? `"${from_name}" <${fromEmail}>`
      : fromEmail;

    const info = await transporter.sendMail({ from, to, subject, html });
    return NextResponse.json({ success: true, messageId: info.messageId });
  } catch (err) {
    console.error('[send-email] SMTP error:', err);
    return NextResponse.json(
      { success: false, error: 'SMTP send failed' },
      { status: 500 },
    );
  }
}

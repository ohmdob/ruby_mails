import { NextResponse } from "next/server";
import { exec } from "child_process";
import { promisify } from "util";

const execAsync = promisify(exec);

export async function POST() {
  try {
    // Run the sync script using the container's Python environment
    const imapEmail = process.env.IMAP_EMAIL;
    const imapPassword = process.env.IMAP_PASSWORD;
    if (!imapEmail || !imapPassword) {
      return NextResponse.json(
        { success: false, message: "IMAP_EMAIL and IMAP_PASSWORD must be set" },
        { status: 500 }
      );
    }

    const { stdout, stderr } = await execAsync(
      `/opt/venv/bin/python /opt/mail-sync/sync_mails.py --email '${imapEmail}' --password '${imapPassword}' --all-folders`,
      { timeout: 60000, env: { ...process.env, PYTHONUNBUFFERED: "1" } }
    );

    // Parse sync results
    const lines = stdout.split("\n");
    const summaryLine = lines.find((line) => line.includes("Total synced:"));

    return NextResponse.json({
      success: true,
      message: "Sync completed",
      summary: summaryLine || "Sync finished",
      output: stdout,
      error: stderr || null,
    });
  } catch (error) {
    console.error("Sync error:", error);
    return NextResponse.json(
      {
        success: false,
        message: "Sync failed",
        error: error instanceof Error ? error.message : "Unknown error",
      },
      { status: 500 }
    );
  }
}

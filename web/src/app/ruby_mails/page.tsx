"use client";

import { useEffect, useState, useCallback } from "react";
import { 
  Mail, 
  Inbox, 
  Send, 
  Trash2, 
  Archive, 
  Star, 
  RefreshCw,
  Search,
  ChevronLeft,
  Clock,
  Paperclip,
  User,
  AlertCircle
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { supabase, RubyMail } from "@/lib/supabase";
import Link from "next/link";
import { formatDistanceToNow } from "date-fns";

type FolderType = "all" | "inbox" | "sent" | "trash" | "archive";

export default function RubyMailsPage() {
  const [mails, setMails] = useState<RubyMail[]>([]);
  const [selectedMail, setSelectedMail] = useState<RubyMail | null>(null);
  const [activeFolder, setActiveFolder] = useState<FolderType>("inbox");
  const [searchQuery, setSearchQuery] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [unreadCounts, setUnreadCounts] = useState<Record<string, number>>({});
  const [lastSync, setLastSync] = useState<Date | null>(null);
  const [now, setNow] = useState<Date>(new Date()); // For updating "X minutes ago" text
  const [isSyncing, setIsSyncing] = useState(false);

  // Fetch mails
  const fetchMails = useCallback(async () => {
    try {
      setIsLoading(true);
      setError(null);

      let query = supabase
        .from("ruby_mails_tb")
        .select("*")
        .eq("account_email", "ruby@rubyclaw.tech")
        .order("received_at", { ascending: false });

      if (activeFolder !== "all") {
        query = query.eq("folder", activeFolder);
      }

      const { data, error: fetchError } = await query;

      if (fetchError) throw fetchError;
      
      setMails(data || []);
      setLastSync(new Date());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch mails");
    } finally {
      setIsLoading(false);
    }
  }, [activeFolder]);

  // Fetch unread counts
  const fetchUnreadCounts = useCallback(async () => {
    const { data } = await supabase
      .from("ruby_mails_unread_count")
      .select("folder, unread_count")
      .eq("account_email", "ruby@rubyclaw.tech");

    if (data) {
      const counts: Record<string, number> = {};
      data.forEach((item: { folder: string; unread_count: number }) => {
        counts[item.folder] = item.unread_count;
      });
      setUnreadCounts(counts);
    }
  }, []);

  // Trigger server-side sync (runs sync_mails.py)
  const triggerSync = useCallback(async () => {
    try {
      setIsSyncing(true);
      const response = await fetch("/api/sync", {
        method: "POST",
      });
      
      const result = await response.json();
      
      if (result.success) {
        // After sync completes, refresh the data
        await fetchMails();
        await fetchUnreadCounts();
        setLastSync(new Date());
      } else {
        console.error("Sync failed:", result.error);
      }
    } catch (err) {
      console.error("Failed to trigger sync:", err);
    } finally {
      setIsSyncing(false);
    }
  }, [fetchMails, fetchUnreadCounts]);

  // Update "now" every minute to refresh the "X minutes ago" text
  useEffect(() => {
    const timer = setInterval(() => {
      setNow(new Date());
    }, 60000); // Update every minute
    return () => clearInterval(timer);
  }, []);

  // Trigger sync on first page load
  useEffect(() => {
    triggerSync();
  }, []); // Empty dependency array = run once on mount

  // Setup realtime subscription
  useEffect(() => {
    fetchMails();
    fetchUnreadCounts();

    // Subscribe to changes
    const subscription = supabase
      .channel("ruby_mails_changes")
      .on(
        "postgres_changes",
        {
          event: "*",
          schema: "public",
          table: "ruby_mails_tb",
          filter: "account_email=eq.ruby@rubyclaw.tech",
        },
        (payload) => {
          console.log("Realtime update:", payload);
          
          // Update lastSync on any realtime event
          setLastSync(new Date());
          
          if (payload.eventType === "INSERT") {
            const newMail = payload.new as RubyMail;
            setMails((prev) => {
              // Avoid duplicates
              if (prev.find((m) => m.id === newMail.id)) return prev;
              return [newMail, ...prev];
            });
            fetchUnreadCounts();
          } else if (payload.eventType === "UPDATE") {
            const updatedMail = payload.new as RubyMail;
            setMails((prev) =>
              prev.map((m) => (m.id === updatedMail.id ? updatedMail : m))
            );
            if (selectedMail?.id === updatedMail.id) {
              setSelectedMail(updatedMail);
            }
            fetchUnreadCounts();
          } else if (payload.eventType === "DELETE") {
            const deletedMail = payload.old as RubyMail;
            setMails((prev) => prev.filter((m) => m.id !== deletedMail.id));
            if (selectedMail?.id === deletedMail.id) {
              setSelectedMail(null);
            }
            fetchUnreadCounts();
          }
        }
      )
      .subscribe();

    // Auto-refresh every 30 seconds as fallback
    const interval = setInterval(() => {
      fetchMails();
      fetchUnreadCounts();
    }, 30000);

    return () => {
      subscription.unsubscribe();
      clearInterval(interval);
    };
  }, [fetchMails, fetchUnreadCounts, selectedMail?.id]);

  // Filter mails by search query
  const filteredMails = mails.filter((mail) => {
    if (!searchQuery) return true;
    const query = searchQuery.toLowerCase();
    return (
      mail.subject?.toLowerCase().includes(query) ||
      mail.from_email.toLowerCase().includes(query) ||
      mail.from_name?.toLowerCase().includes(query) ||
      mail.body_text?.toLowerCase().includes(query)
    );
  });

  // Mark as read
  const markAsRead = async (mailId: string) => {
    const { error } = await supabase
      .from("ruby_mails_tb")
      .update({ is_read: true })
      .eq("id", mailId);

    if (error) {
      console.error("Failed to mark as read:", error);
    }
  };

  // Handle mail selection
  const handleSelectMail = (mail: RubyMail) => {
    setSelectedMail(mail);
    if (!mail.is_read) {
      markAsRead(mail.id);
    }
  };

  const folders: { id: FolderType; label: string; icon: React.ReactNode }[] = [
    { id: "inbox", label: "Inbox", icon: <Inbox className="w-4 h-4" /> },
    { id: "sent", label: "Sent", icon: <Send className="w-4 h-4" /> },
    { id: "archive", label: "Archive", icon: <Archive className="w-4 h-4" /> },
    { id: "trash", label: "Trash", icon: <Trash2 className="w-4 h-4" /> },
  ];

  return (
    <div className="min-h-screen bg-background">
      {/* Header */}
      <header className="border-b border-border/50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-4">
              <Link href="/">
                <Button variant="ghost" size="icon">
                  <ChevronLeft className="w-5 h-5" />
                </Button>
              </Link>
              <div className="flex items-center gap-2">
                <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-rose-500 to-rose-700 flex items-center justify-center">
                  <Mail className="w-4 h-4 text-white" />
                </div>
                <div>
                  <h1 className="font-bold text-lg">Ruby Mail</h1>
                  <p className="text-xs text-muted-foreground">ruby@rubyclaw.tech</p>
                </div>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <span className={`w-2 h-2 rounded-full ${lastSync ? 'bg-green-500 animate-pulse' : 'bg-yellow-500'}`} />
                {lastSync ? `Synced ${formatDistanceToNow(lastSync, { addSuffix: false })} ago` : 'Syncing...'}
              </div>
              <Button 
                variant="outline" 
                size="sm" 
                onClick={triggerSync}
                disabled={isSyncing || isLoading}
                title="Sync with mailserver (runs sync_mails.py)"
              >
                <RefreshCw className={`w-4 h-4 ${isSyncing ? 'animate-spin' : ''}`} />
              </Button>
            </div>
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto">
        <div className="flex h-[calc(100vh-64px)]">
          {/* Sidebar */}
          <aside className="w-64 border-r border-border/50 p-4 hidden md:block">
            <div className="space-y-1">
              {folders.map((folder) => (
                <button
                  key={folder.id}
                  onClick={() => setActiveFolder(folder.id)}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-sm transition-colors ${
                    activeFolder === folder.id
                      ? "bg-rose-500/10 text-rose-500"
                      : "hover:bg-muted text-muted-foreground hover:text-foreground"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    {folder.icon}
                    <span>{folder.label}</span>
                  </div>
                  {unreadCounts[folder.id] > 0 && (
                    <Badge variant="secondary" className="text-xs">
                      {unreadCounts[folder.id]}
                    </Badge>
                  )}
                </button>
              ))}
            </div>

            <Separator className="my-4" />

            <div className="space-y-3">
              <div className="text-xs font-medium text-muted-foreground uppercase">
                Stats
              </div>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Total</span>
                  <span className="font-medium">{mails.length}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Unread</span>
                  <span className="font-medium">
                    {mails.filter((m) => !m.is_read).length}
                </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-muted-foreground">Starred</span>
                  <span className="font-medium">
                    {mails.filter((m) => m.is_starred).length}
                  </span>
                </div>
              </div>
            </div>
          </aside>

          {/* Mail List */}
          <div className="flex-1 flex flex-col border-r border-border/50">
            {/* Search */}
            <div className="p-4 border-b border-border/50">
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted-foreground" />
                <Input
                  placeholder="Search mails..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="pl-10"
                />
              </div>
            </div>

            {/* Error */}
            {error && (
              <div className="p-4 m-4 rounded-lg bg-destructive/10 text-destructive flex items-center gap-2">
                <AlertCircle className="w-4 h-4" />
                {error}
              </div>
            )}

            {/* List */}
            <div className="flex-1 overflow-y-auto">
              {isLoading && mails.length === 0 ? (
                <div className="flex items-center justify-center h-full text-muted-foreground">
                  <RefreshCw className="w-6 h-6 animate-spin mr-2" />
                  Loading mails...
                </div>
              ) : filteredMails.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-muted-foreground">
                  <Mail className="w-12 h-12 mb-4 opacity-20" />
                  <p>No mails found</p>
                </div>
              ) : (
                <div className="divide-y divide-border/50">
                  {filteredMails.map((mail) => (
                    <button
                      key={mail.id}
                      onClick={() => handleSelectMail(mail)}
                      className={`w-full text-left p-4 hover:bg-muted/50 transition-colors ${
                        selectedMail?.id === mail.id ? "bg-muted" : ""
                      } ${!mail.is_read ? "bg-rose-500/5" : ""}`}
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 mb-1">
                            {!mail.is_read && (
                              <span className="w-2 h-2 rounded-full bg-rose-500" />
                            )}
                            {mail.is_starred && (
                              <Star className="w-3 h-3 fill-yellow-500 text-yellow-500" />
                            )}
                            <span className={`truncate ${!mail.is_read ? "font-semibold" : ""}`}>
                              {mail.from_name || mail.from_email}
                            </span>
                          </div>
                          <p className={`text-sm truncate ${!mail.is_read ? "font-medium" : "text-muted-foreground"}`}>
                            {mail.subject || "(no subject)"}
                          </p>
                          <p className="text-xs w-[250px] text-muted-foreground mt-1">
                            {mail.body_text?.slice(0, 200)}
                          </p>
                        </div>
                        <div className="flex flex-col items-end gap-1">
                          <span className="text-xs text-muted-foreground whitespace-nowrap">
                            {mail.received_at
                              ? formatDistanceToNow(new Date(mail.received_at), { addSuffix: true })
                              : ""}
                          </span>
                          {mail.has_attachments && (
                            <Paperclip className="w-3 h-3 text-muted-foreground" />
                          )}
                        </div>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Mail Detail */}
          <div className="flex-1 hidden lg:flex flex-col">
            {selectedMail ? (
              <>
                <div className="p-6 border-b border-border/50">
                  <div className="flex items-start justify-between mb-4">
                    <h2 className="text-xl font-semibold">
                      {selectedMail.subject || "(no subject)"}
                    </h2>
                    <div className="flex items-center gap-2">
                      {selectedMail.is_starred && (
                        <Star className="w-5 h-5 fill-yellow-500 text-yellow-500" />
                      )}
                      <span className="text-xs text-muted-foreground">
                        {selectedMail.folder}
                      </span>
                    </div>
                  </div>

                  <div className="flex items-center gap-3 mb-4">
                    <div className="w-10 h-10 rounded-full bg-muted flex items-center justify-center">
                      <User className="w-5 h-5 text-muted-foreground" />
                    </div>
                    <div className="flex-1">
                      <div className="font-medium">
                        {selectedMail.from_name || selectedMail.from_email}
                      </div>
                      <div className="text-sm text-muted-foreground">
                        {selectedMail.from_email}
                      </div>
                    </div>
                    <div className="text-right text-sm text-muted-foreground">
                      <div className="flex items-center gap-1">
                        <Clock className="w-3 h-3" />
                        {selectedMail.received_at
                          ? new Date(selectedMail.received_at).toLocaleString()
                          : ""}
                      </div>
                    </div>
                  </div>

                  {selectedMail.to_emails && selectedMail.to_emails.length > 0 && (
                    <div className="text-sm text-muted-foreground mb-2">
                      <span className="font-medium">To:</span>{" "}
                      {selectedMail.to_emails.map((e) => e.email).join(", ")}
                    </div>
                  )}

                  {selectedMail.has_attachments && selectedMail.attachments && (
                    <div className="flex flex-wrap gap-2 mt-4">
                      {selectedMail.attachments.map((att, idx) => (
                        <Badge key={idx} variant="secondary" className="gap-1">
                          <Paperclip className="w-3 h-3" />
                          {att.filename}
                          <span className="text-muted-foreground">
                            ({Math.round(att.size / 1024)}KB)
                          </span>
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>

                <div className="flex-1 p-6 overflow-y-auto">
                  {selectedMail.body_html ? (
                    <div
                      className="prose prose-sm dark:prose-invert max-w-none"
                      dangerouslySetInnerHTML={{ __html: selectedMail.body_html }}
                    />
                  ) : (
                    <pre className="whitespace-pre-wrap font-sans text-sm">
                      {selectedMail.body_text || "(no content)"}
                    </pre>
                  )}
                </div>
              </>
            ) : (
              <div className="flex flex-col items-center justify-center h-full text-muted-foreground">
                <Mail className="w-16 h-16 mb-4 opacity-20" />
                <p>Select an email to view</p>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

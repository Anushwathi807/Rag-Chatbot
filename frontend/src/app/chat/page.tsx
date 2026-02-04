"use client";
import { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { Send, Bot, LogOut, FileText, Activity, Sparkles, History, Plus, MessageSquare, ChevronLeft, ChevronRight } from "lucide-react";

interface Message {
  role: "user" | "bot";
  content: string;
  sources?: string[];
  score?: number;
}

interface Conversation {
  id: string;
  title: string;
  created_at: string;
  message_count: number;
}

export default function ChatPage() {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(false);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (!token) router.push("/");
    else fetchHistory();
  }, [router]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const fetchHistory = async () => {
    try {
      const token = localStorage.getItem("token");
      const res = await fetch("http://127.0.0.1:8000/history", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token }),
      });
      const data = await res.json();
      if (res.ok) {
        setConversations(data.conversations || []);
      }
    } catch (err) {
      console.error("Failed to fetch history:", err);
    }
  };

  const loadConversation = async (convId: string) => {
    try {
      const token = localStorage.getItem("token");
      const res = await fetch(`http://127.0.0.1:8000/conversation/${convId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token }),
      });
      const data = await res.json();
      if (res.ok) {
        setMessages(data.messages || []);
        setConversationId(convId);
        setSidebarOpen(false);
      }
    } catch (err) {
      console.error("Failed to load conversation:", err);
    }
  };

  const startNewChat = () => {
    setMessages([]);
    setConversationId(null);
    setSidebarOpen(false);
  };

  const handleLogout = () => {
    localStorage.removeItem("token");
    router.push("/");
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;

    const newMessages = [...messages, { role: "user", content: query } as Message];
    setMessages(newMessages);
    setQuery("");
    setLoading(true);

    try {
      const token = localStorage.getItem("token");

      const res = await fetch("http://127.0.0.1:8000/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: query,
          token: token,
          conversation_id: conversationId
        }),
      });

      const data = await res.json();

      if (!res.ok) throw new Error(data.detail || "Error fetching response");

      // Update conversation ID if new
      if (data.conversation_id && !conversationId) {
        setConversationId(data.conversation_id);
        fetchHistory(); // Refresh history to show new conversation
      }

      setMessages((prev) => [
        ...prev,
        {
          role: "bot",
          content: data.answer,
          sources: data.sources,
          score: data.score,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "bot",
          content: "Sorry, I couldn't process your request. Please try again.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    const now = new Date();
    const diffDays = Math.floor((now.getTime() - date.getTime()) / (1000 * 60 * 60 * 24));

    if (diffDays === 0) return "Today";
    if (diffDays === 1) return "Yesterday";
    if (diffDays < 7) return `${diffDays} days ago`;
    return date.toLocaleDateString();
  };

  return (
    <div className="relative flex h-screen">
      {/* History Sidebar */}
      <div className={`history-sidebar ${sidebarOpen ? 'open' : ''}`}>
        <div className="p-4 border-b border-white/10">
          <button
            onClick={startNewChat}
            className="w-full flex items-center justify-center gap-2 py-3 px-4 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-medium hover:opacity-90 transition"
          >
            <Plus size={18} />
            New Chat
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-3">
          <div className="text-xs text-white/40 uppercase tracking-wider mb-3 px-2">
            Chat History
          </div>

          {conversations.length === 0 ? (
            <div className="text-center text-white/30 text-sm py-8">
              No conversations yet
            </div>
          ) : (
            <div className="space-y-1">
              {conversations.map((conv) => (
                <button
                  key={conv.id}
                  onClick={() => loadConversation(conv.id)}
                  className={`history-item w-full text-left p-3 rounded-xl transition ${conversationId === conv.id ? 'active' : ''
                    }`}
                >
                  <div className="flex items-start gap-3">
                    <MessageSquare size={16} className="text-indigo-400 mt-1 shrink-0" />
                    <div className="flex-1 min-w-0">
                      <p className="text-sm text-white/90 truncate">{conv.title}</p>
                      <p className="text-xs text-white/40 mt-1">
                        {formatDate(conv.created_at)} • {conv.message_count} messages
                      </p>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Sidebar Toggle Button */}
      <button
        onClick={() => setSidebarOpen(!sidebarOpen)}
        className={`sidebar-toggle ${sidebarOpen ? 'open' : ''}`}
      >
        {sidebarOpen ? <ChevronLeft size={20} /> : <History size={20} />}
      </button>

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <header className="glass-card relative z-10 mx-4 mt-4 flex items-center justify-between px-6 py-4 rounded-2xl">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 shadow-lg">
              <Sparkles className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">Rag Chatbot</h1>
              <div className="flex items-center gap-2">
                <div className="status-online" />
                <span className="text-xs text-green-400 font-medium">Online</span>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium text-white/70 hover:text-white hover:bg-white/10 transition-all md:hidden"
            >
              <History size={18} />
            </button>
            <button
              onClick={handleLogout}
              className="flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium text-white/70 hover:text-white hover:bg-white/10 transition-all"
            >
              <LogOut size={18} />
              Sign Out
            </button>
          </div>
        </header>

        {/* Chat Area */}
        <main className="flex-1 overflow-y-auto p-4 sm:p-6">
          <div className="mx-auto max-w-3xl space-y-4">
            {messages.length === 0 && (
              <div className="mt-20 text-center animate-fadeInUp">
                <div className="inline-flex items-center justify-center w-20 h-20 rounded-2xl bg-gradient-to-br from-indigo-500/20 to-purple-600/20 mb-4">
                  <Bot className="w-10 h-10 text-indigo-400" />
                </div>
                <h3 className="text-xl font-semibold text-white mb-2">How can I help you today?</h3>
                <p className="text-white/50 max-w-md mx-auto">
                  Ask me anything and I'll do my best to assist you with accurate, helpful information.
                </p>
              </div>
            )}

            {messages.map((msg, idx) => (
              <div
                key={idx}
                className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"} animate-fadeInUp`}
              >
                <div
                  className={`relative max-w-[85%] rounded-2xl px-5 py-4 text-sm leading-relaxed ${msg.role === "user"
                    ? "message-user"
                    : "message-bot"
                    }`}
                >
                  <div className="flex gap-3">
                    {msg.role === "bot" && (
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600">
                        <Bot className="h-4 w-4 text-white" />
                      </div>
                    )}
                    <div className="flex-1">
                      <p className="whitespace-pre-wrap">{msg.content}</p>

                      {/* RAG Sources */}
                      {msg.role === "bot" && msg.sources && msg.sources.length > 0 && (
                        <div className="mt-4 rounded-xl bg-white/5 p-4 text-xs border border-white/10">
                          <div className="mb-3 flex items-center gap-2 font-semibold text-white/60">
                            <FileText size={14} />
                            <span>Verified Sources</span>
                            {msg.score !== undefined && msg.score > 0 && (
                              <span className={`ml-auto flex items-center gap-1 px-2 py-1 rounded-full text-xs ${msg.score < 0.8
                                ? 'bg-green-500/20 text-green-400'
                                : 'bg-orange-500/20 text-orange-400'
                                }`}>
                                <Activity size={12} />
                                Match: {((1.5 - msg.score) * 100).toFixed(0)}%
                              </span>
                            )}
                          </div>
                          <div className="space-y-2">
                            {msg.sources.map((src, i) => (
                              <div
                                key={i}
                                className="border-l-2 border-indigo-500/50 pl-3 text-white/50 italic"
                              >
                                "{src.substring(0, 100)}..."
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            ))}

            {/* Typing Indicator */}
            {loading && (
              <div className="flex justify-start animate-fadeInUp">
                <div className="message-bot rounded-2xl px-5 py-4 flex items-center gap-3">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600">
                    <Bot className="h-4 w-4 text-white" />
                  </div>
                  <div className="flex gap-1.5">
                    <div className="typing-dot" />
                    <div className="typing-dot" />
                    <div className="typing-dot" />
                  </div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>
        </main>

        {/* Input Area */}
        <footer className="relative z-10 p-4">
          <div className="mx-auto max-w-3xl">
            <form onSubmit={handleSend} className="glass-card p-2 flex items-center gap-2 rounded-2xl">
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Type your message..."
                className="glass-input flex-1 rounded-xl px-5 py-3.5 text-sm text-white bg-transparent border-none focus:ring-0 focus:shadow-none"
              />
              <button
                type="submit"
                disabled={loading || !query.trim()}
                className="glow-button rounded-xl p-3.5 text-white transition disabled:opacity-50 disabled:cursor-not-allowed"
              >
                <Send size={18} />
              </button>
            </form>
            <div className="mt-3 text-center text-xs text-white/40">
              AI can make mistakes. Check the verified sources for accuracy.
            </div>
          </div>
        </footer>
      </div>

      {/* Overlay for mobile */}
      {sidebarOpen && (
        <div
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}
    </div>
  );
}


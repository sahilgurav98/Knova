// frontend/src/components/layout/AppShell.jsx
import React, { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  FileText,
  Loader2,
  LogOut,
  Menu,
  MessageSquare,
  Plus,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
  UserCheck,
  X,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import api from "../../services/api";

export default function AppShell({
  children,
  conversations = null,
  activeConversationId = null,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
  documents = null,
  onRetryDocument,
  onDeleteDocument,
  onOpenQuizModal,
  onQuickGeneralQuestion,
}) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [convSearch, setConvSearch] = useState("");
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [sidebarConversations, setSidebarConversations] = useState([]);
  const [sidebarDocuments, setSidebarDocuments] = useState([]);

  const shouldFetchConversations = conversations === null;
  const shouldFetchDocuments = documents === null;

  useEffect(() => {
    if (!user || (!shouldFetchConversations && !shouldFetchDocuments)) return;
    let cancelled = false;
    const tasks = [];
    if (shouldFetchConversations) tasks.push(api.get("/chat/conversations"));
    if (shouldFetchDocuments) tasks.push(api.get("/documents"));

    Promise.all(tasks)
      .then((results) => {
        if (cancelled) return;
        let idx = 0;
        if (shouldFetchConversations) {
          setSidebarConversations(results[idx++]?.data?.conversations || []);
        }
        if (shouldFetchDocuments) {
          setSidebarDocuments(results[idx]?.data?.documents || []);
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [user, location.pathname, shouldFetchConversations, shouldFetchDocuments]);

  const conversationItems = conversations ?? sidebarConversations;
  const documentItems = documents ?? sidebarDocuments;

  const filteredConversations = useMemo(() => {
    const q = convSearch.trim().toLowerCase();
    if (!q) return conversationItems;
    return conversationItems.filter((c) => (c.title || "").toLowerCase().includes(q));
  }, [conversationItems, convSearch]);

  const initials = useMemo(() => {
    const parts = (user?.name || "Student").trim().split(/\s+/);
    return parts
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase() || "")
      .join("");
  }, [user?.name]);

  const handleLogout = () => {
    logout();
    navigate("/");
  };

  const navItems = [
    { to: "/workspace", label: "AI Workspace", icon: MessageSquare },
    { to: "/analytics", label: "Performance Stats", icon: BarChart3 },
    { to: "/onboarding", label: "Learning Profile", icon: UserCheck },
  ];

  const sidebarContent = (isMobile = false) => {
    const isCollapsed = !isMobile && collapsed;
    return (
      <div className="flex flex-col justify-between h-full">
        <div className="p-3.5 space-y-4 overflow-y-auto flex-1">
          {/* Brand Header */}
          <div className="flex items-center justify-between border-b border-white/10 pb-3.5">
            {!isCollapsed && (
              <Link
                to="/workspace"
                onClick={() => setMobileOpen(false)}
                className="flex items-center gap-2.5 group"
              >
                <img
                  src="/assets/knova-logo.png"
                  alt="Knova"
                  className="h-8 w-8 object-cover rounded-full brand-logo"
                />
                <div>
                  <span className="font-editorial text-xl tracking-tight text-white block leading-none">
                    Knova
                  </span>
                  <span className="text-[10px] uppercase tracking-[0.18em] text-blue-400/90">
                    Study OS
                  </span>
                </div>
              </Link>
            )}
            {isMobile ? (
              <button
                type="button"
                onClick={() => setMobileOpen(false)}
                className="p-1.5 rounded-lg border border-white/10 text-slate-400 hover:text-white"
              >
                <X size={16} />
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setCollapsed((c) => !c)}
                className="p-1.5 rounded-lg border border-white/10 text-slate-400 hover:text-white hover:border-blue-500/50 transition-colors"
                title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              >
                {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
              </button>
            )}
          </div>

          {/* Primary Navigation */}
          <nav className="space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = location.pathname === item.to;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileOpen(false)}
                  title={isCollapsed ? item.label : undefined}
                  className={`flex items-center ${isCollapsed ? "justify-center" : "gap-2.5"} px-3 py-2.5 rounded-xl text-sm border transition-all ${
                    active
                      ? "border-blue-500/60 bg-gradient-to-r from-blue-600/20 to-indigo-900/20 text-white blue-glow"
                      : "border-transparent text-slate-300 hover:bg-white/[0.04] hover:text-white"
                  }`}
                >
                  <Icon size={16} className={active ? "text-blue-400 shrink-0" : "text-slate-400 shrink-0"} />
                  {!isCollapsed && <span className="font-medium">{item.label}</span>}
                </Link>
              );
            })}
          </nav>

          {!isCollapsed && (
            <>
              {/* Quick Study Actions */}
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    if (onOpenQuizModal) onOpenQuizModal();
                    else navigate("/workspace?quiz=1");
                  }}
                  className="flex items-center justify-center gap-1.5 px-2.5 py-2 rounded-xl text-xs font-medium bg-gradient-to-r from-blue-600 to-indigo-600 text-white hover:from-blue-500 hover:to-indigo-500 blue-glow transition-all"
                >
                  <Sparkles size={13} />
                  <span>Quiz Studio</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setMobileOpen(false);
                    if (onQuickGeneralQuestion) onQuickGeneralQuestion();
                    else navigate("/workspace");
                  }}
                  className="flex items-center justify-center gap-1.5 px-2.5 py-2 rounded-xl text-xs font-medium border border-white/10 bg-[#0d1320] text-slate-200 hover:border-blue-500/50 transition-colors"
                >
                  <BookOpen size={13} className="text-blue-400" />
                  <span>Quick Ask</span>
                </button>
              </div>

              {/* Conversations */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                    Sessions ({conversationItems.length})
                  </span>
                  {onNewConversation && (
                    <button
                      type="button"
                      onClick={() => {
                        setMobileOpen(false);
                        onNewConversation();
                      }}
                      className="px-2 py-1 rounded-lg border border-white/10 text-slate-300 hover:border-blue-500/60 hover:text-white text-[11px] flex items-center gap-1 transition-colors"
                    >
                      <Plus size={12} /> New
                    </button>
                  )}
                </div>

                {conversationItems.length > 4 && (
                  <div className="relative">
                    <Search size={12} className="absolute left-2.5 top-2.5 text-slate-500" />
                    <input
                      type="text"
                      value={convSearch}
                      onChange={(e) => setConvSearch(e.target.value)}
                      placeholder="Filter sessions..."
                      className="w-full pl-7 pr-2.5 py-1.5 text-xs rounded-lg bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-slate-200 placeholder:text-slate-500"
                    />
                  </div>
                )}

                <div className="space-y-1 max-h-52 overflow-y-auto pr-0.5">
                  {filteredConversations.map((c) => {
                    const isActive = c.id === activeConversationId;
                    return (
                      <div
                        key={c.id}
                        className={`group flex items-center justify-between px-2.5 py-2 rounded-xl text-xs border cursor-pointer transition-colors ${
                          isActive
                            ? "border-blue-500/60 bg-blue-950/35 text-white"
                            : "border-transparent bg-white/[0.02] text-slate-300 hover:border-white/10 hover:bg-white/[0.04]"
                        }`}
                        onClick={() => {
                          setMobileOpen(false);
                          if (onSelectConversation) onSelectConversation(c.id);
                          else navigate(`/workspace?conversation=${c.id}`);
                        }}
                      >
                        <span className="truncate pr-2">{c.title}</span>
                        {onDeleteConversation && (
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onDeleteConversation(c.id);
                            }}
                            className="opacity-0 group-hover:opacity-100 focus:opacity-100 text-slate-400 hover:text-rose-400 transition-opacity"
                            title="Delete conversation"
                          >
                            <Trash2 size={13} />
                          </button>
                        )}
                      </div>
                    );
                  })}
                  {filteredConversations.length === 0 && (
                    <p className="text-xs text-slate-500 py-1.5 px-1">
                      {convSearch ? "No matching sessions." : "No study sessions yet."}
                    </p>
                  )}
                </div>
              </div>

              {/* Documents */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
                    Library ({documentItems.length})
                  </span>
                </div>
                <div className="space-y-1.5 max-h-40 overflow-y-auto pr-0.5">
                  {documentItems.map((d) => (
                    <div
                      key={d.id}
                      className="group flex items-center justify-between gap-2 px-2.5 py-2 rounded-xl text-xs border border-white/[0.07] bg-[#070a12]"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <FileText size={13} className="text-blue-400 shrink-0" />
                        <div className="min-w-0">
                          <div className="truncate text-slate-200">{d.filename}</div>
                          {d.status === "ready" && d.chunk_count > 0 && (
                            <div className="text-[10px] text-slate-500">{d.chunk_count} indexed chunks</div>
                          )}
                        </div>
                      </div>
                      <div className="flex items-center gap-1 shrink-0">
                        {d.status === "processing" || d.status === "uploaded" ? (
                          <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md text-[10px] border border-blue-500/40 bg-blue-500/10 text-blue-300">
                            <Loader2 size={10} className="animate-spin" />
                            <span>{d.status}</span>
                          </span>
                        ) : d.status === "failed" ? (
                          <>
                            {onRetryDocument && (
                              <button
                                type="button"
                                onClick={() => onRetryDocument(d.id)}
                                className="p-1 rounded text-amber-300 hover:bg-amber-950/40"
                                title={d.error_message || "Retry processing"}
                              >
                                <RefreshCw size={12} />
                              </button>
                            )}
                            <span
                              className="px-1.5 py-0.5 rounded-md text-[10px] uppercase border border-rose-500/40 bg-rose-500/10 text-rose-300"
                              title={d.error_message || "Processing failed"}
                            >
                              failed
                            </span>
                          </>
                        ) : (
                          <span className="px-1.5 py-0.5 rounded-md text-[10px] uppercase border border-emerald-500/35 bg-emerald-500/10 text-emerald-300">
                            ready
                          </span>
                        )}
                        {onDeleteDocument && (
                          <button
                            type="button"
                            onClick={() => onDeleteDocument(d.id)}
                            className="opacity-0 group-hover:opacity-100 p-0.5 text-slate-500 hover:text-rose-400 transition-opacity"
                            title="Delete document"
                          >
                            <Trash2 size={12} />
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                  {documentItems.length === 0 && (
                    <p className="text-xs text-slate-500 py-1 px-1">No study files uploaded yet.</p>
                  )}
                </div>
              </div>
            </>
          )}
        </div>

        {/* User Footer */}
        <div className="p-3.5 border-t border-white/10 space-y-2.5 bg-[#080c14]">
          {!isCollapsed && user && (
            <div className="flex items-center gap-2.5">
              <div className="h-8 w-8 rounded-full bg-gradient-to-br from-blue-600 to-indigo-600 flex items-center justify-center text-xs font-semibold text-white shrink-0">
                {initials}
              </div>
              <div className="min-w-0">
                <div className="text-xs font-medium text-white truncate">{user.name}</div>
                <div className="text-[11px] text-slate-400 truncate">{user.email}</div>
              </div>
            </div>
          )}
          <button
            type="button"
            onClick={handleLogout}
            title="Logout"
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-xs border border-white/10 text-slate-300 hover:border-rose-500/50 hover:bg-rose-950/20 hover:text-white transition-colors"
          >
            <LogOut size={14} />
            {!isCollapsed && <span>Sign Out</span>}
          </button>
        </div>
      </div>
    );
  };

  return (
    <div className="min-h-screen bg-[#06080d] text-slate-100 flex flex-col lg:flex-row">
      {/* Mobile Header */}
      <div className="lg:hidden flex items-center justify-between px-4 py-3 border-b border-white/10 bg-[#0a0e17]/95 backdrop-blur-md sticky top-0 z-30">
        <Link to="/workspace" className="flex items-center gap-2">
          <img src="/assets/knova-logo.png" alt="Knova" className="h-7 w-7 object-cover rounded-full brand-logo" />
          <span className="font-editorial text-xl text-white">Knova</span>
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen(true)}
          className="p-2 rounded-lg border border-white/10 text-slate-300 hover:text-white"
          aria-label="Open navigation"
        >
          <Menu size={18} />
        </button>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-72 max-w-[85vw] bg-[#0a0e17] border-r border-white/10 h-full">
            {sidebarContent(true)}
          </div>
          <div className="flex-1 bg-black/65 backdrop-blur-xs" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:flex ${
          collapsed ? "w-[72px]" : "w-72"
        } shrink-0 border-r border-white/10 bg-[#0a0e17]/95 flex-col transition-all duration-200 h-screen sticky top-0`}
      >
        {sidebarContent(false)}
      </aside>

      <main className="flex-1 min-w-0 flex flex-col">{children}</main>
    </div>
  );
}

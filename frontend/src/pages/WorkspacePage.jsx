// frontend/src/pages/WorkspacePage.jsx
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  BookOpen,
  Check,
  Copy,
  Edit3,
  FileText,
  FileUp,
  Loader2,
  Plus,
  RefreshCw,
  RotateCcw,
  Send,
  Sparkles,
  Square,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import AppShell from "../components/layout/AppShell";
import MarkdownRenderer from "../components/MarkdownRenderer";
import QuizStudioModal from "../components/QuizStudioModal";
import { useAuth } from "../context/AuthContext";
import api, { API_BASE_URL } from "../services/api";

export default function WorkspacePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user } = useAuth();

  const [conversations, setConversations] = useState([]);
  const [activeConv, setActiveConv] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [quizzes, setQuizzes] = useState([]);

  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [streamStatus, setStreamStatus] = useState("");
  const [uploading, setUploading] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [errorBanner, setErrorBanner] = useState(null); // { message: string, retryChat: boolean }
  const [copiedId, setCopiedId] = useState(null);
  const [editingTitle, setEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");
  const [messageQuizzes, setMessageQuizzes] = useState({}); // { [msgId]: QuizSummary[] }

  // Quiz Studio state
  const [showQuizModal, setShowQuizModal] = useState(searchParams.get("quiz") === "1");
  const [quizForm, setQuizForm] = useState({
    topic: searchParams.get("topic") || "",
    document_id: "",
    quiz_type: "mcq",
    difficulty: "medium",
    num_questions: 5,
  });
  const [generatingQuiz, setGeneratingQuiz] = useState(false);
  const [activeQuiz, setActiveQuiz] = useState(null);
  const [answers, setAnswers] = useState({});
  const [submittingQuiz, setSubmittingQuiz] = useState(false);
  const [quizResult, setQuizResult] = useState(null);
  const [quizError, setQuizError] = useState("");

  const fileInputRef = useRef(null);
  const messagesContainerRef = useRef(null);
  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);
  const abortControllerRef = useRef(null);
  const initialLoadedRef = useRef(false);

  const showError = useCallback((message, retryChat = false) => {
    setErrorBanner({ message, retryChat });
  }, []);

  const loadWorkspaceData = useCallback(
    async (selectConvId = null) => {
      try {
        const [convRes, docRes, quizRes] = await Promise.all([
          api.get("/chat/conversations"),
          api.get("/documents"),
          api.get("/quizzes"),
        ]);
        const convList = convRes.data.conversations || [];
        setConversations(convList);
        setDocuments(docRes.data.documents || []);
        setQuizzes(quizRes.data.quizzes || []);

        const targetId =
          selectConvId ||
          searchParams.get("conversation") ||
          activeConv?.id ||
          convList[0]?.id;

        if (targetId) {
          const detail = await api.get(`/chat/conversations/${targetId}`);
          setActiveConv(detail.data.conversation);
          setTitleDraft(detail.data.conversation.title);
        } else {
          setActiveConv(null);
        }
      } catch (err) {
        showError(err.message, false);
      }
    },
    [activeConv?.id, searchParams, showError]
  );

  // Initial load & URL param reactions
  useEffect(() => {
    if (!initialLoadedRef.current) {
      initialLoadedRef.current = true;
      loadWorkspaceData();
    }
  }, [loadWorkspaceData]);

  useEffect(() => {
    const qParam = searchParams.get("quiz");
    const topicParam = searchParams.get("topic");
    const askParam = searchParams.get("ask");
    const convParam = searchParams.get("conversation");

    if (qParam === "1") {
      setShowQuizModal(true);
    }
    if (topicParam) {
      setQuizForm((prev) => ({ ...prev, topic: topicParam }));
    }
    if (askParam) {
      setInput(askParam);
      setSearchParams({}, { replace: true });
    }
    if (convParam && Number(convParam) !== activeConv?.id) {
      api
        .get(`/chat/conversations/${convParam}`)
        .then((res) => {
          setActiveConv(res.data.conversation);
          setTitleDraft(res.data.conversation.title);
        })
        .catch(() => {});
    }
  }, [searchParams, activeConv?.id, setSearchParams]);

  // Stable document polling only when documents are uploaded/processing
  const hasPendingDocs = useMemo(
    () => documents.some((d) => d.status === "uploaded" || d.status === "processing"),
    [documents]
  );

  useEffect(() => {
    if (!hasPendingDocs) return;
    const timer = setInterval(async () => {
      try {
        const res = await api.get("/documents");
        setDocuments(res.data.documents || []);
      } catch {
        // ignore transient poll error
      }
    }, 2500);
    return () => clearInterval(timer);
  }, [hasPendingDocs]);

  // Auto-resize textarea
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [input]);

  // Smart scroll to bottom
  const scrollToBottom = useCallback((instant = false) => {
    const container = messagesContainerRef.current;
    if (!container) return;
    const distanceFromBottom = container.scrollHeight - container.scrollTop - container.clientHeight;
    if (instant || distanceFromBottom < 180) {
      messagesEndRef.current?.scrollIntoView({ behavior: instant ? "auto" : "smooth" });
    }
  }, []);

  useEffect(() => {
    scrollToBottom(sending);
  }, [activeConv?.messages, sending, scrollToBottom]);

  const handleCreateConversation = async () => {
    setErrorBanner(null);
    try {
      const { data } = await api.post("/chat/conversations", { title: "New Study Session" });
      setActiveConv(data.conversation);
      setTitleDraft(data.conversation.title);
      setEditingTitle(false);
      const listRes = await api.get("/chat/conversations");
      setConversations(listRes.data.conversations || []);
      return data.conversation;
    } catch (err) {
      showError(err.message, false);
      return null;
    }
  };

  const handleSelectConversation = async (id) => {
    if (sending) return;
    setErrorBanner(null);
    try {
      const { data } = await api.get(`/chat/conversations/${id}`);
      setActiveConv(data.conversation);
      setTitleDraft(data.conversation.title);
      setEditingTitle(false);
    } catch (err) {
      showError(err.message, false);
    }
  };

  const handleRenameConversation = async () => {
    if (!activeConv || !titleDraft.trim()) {
      setEditingTitle(false);
      return;
    }
    try {
      const { data } = await api.patch(`/chat/conversations/${activeConv.id}`, { title: titleDraft.trim() });
      setEditingTitle(false);
      setActiveConv(data.conversation);
      setConversations((prev) =>
        prev.map((c) => (c.id === data.conversation.id ? { ...c, title: data.conversation.title } : c))
      );
    } catch (err) {
      showError(err.message, false);
    }
  };

  const handleDeleteConversation = async (id) => {
    try {
      await api.delete(`/chat/conversations/${id}`);
      const remaining = conversations.filter((c) => c.id !== id);
      setConversations(remaining);
      if (activeConv?.id === id) {
        if (remaining[0]?.id) {
          await handleSelectConversation(remaining[0].id);
        } else {
          setActiveConv(null);
        }
      }
    } catch (err) {
      showError(err.message, false);
    }
  };

  const handleStopStreaming = () => {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
  };

  const handleSendMessage = async (customText = null, regenerate = false) => {
    if (sending) return;
    const textToSend = (customText !== null ? customText : input).trim();
    if (!textToSend && !regenerate) return;

    setErrorBanner(null);
    setSending(true);
    setStreamStatus("Connecting to Knova...");

    let convId = activeConv?.id;
    try {
      if (!convId) {
        const created = await api.post("/chat/conversations", {
          title: textToSend.slice(0, 60) || "Study Session",
        });
        convId = created.data.conversation.id;
        setActiveConv(created.data.conversation);
        setTitleDraft(created.data.conversation.title);
      }
    } catch (err) {
      setSending(false);
      setStreamStatus("");
      showError(err.message, false);
      return;
    }

    if (!regenerate) {
      setInput("");
    }

    const tempUserId = `user-${Date.now()}`;
    const streamingMessageId = `stream-${Date.now()}`;

    setActiveConv((prev) => {
      const existingMsgs = prev?.messages || [];
      let baseMsgs = existingMsgs;
      if (regenerate) {
        // Trim trailing assistant messages after the last user message optimistically
        let lastUserIdx = -1;
        for (let i = existingMsgs.length - 1; i >= 0; i--) {
          if (existingMsgs[i].role === "user") {
            lastUserIdx = i;
            break;
          }
        }
        baseMsgs = lastUserIdx >= 0 ? existingMsgs.slice(0, lastUserIdx + 1) : existingMsgs;
      } else {
        baseMsgs = [
          ...existingMsgs,
          { id: tempUserId, role: "user", content: textToSend, citations: [], status: "completed" },
        ];
      }

      return {
        ...(prev || { id: convId, title: textToSend.slice(0, 60) }),
        messages: [
          ...baseMsgs,
          { id: streamingMessageId, role: "assistant", content: "", citations: [], status: "streaming" },
        ],
      };
    });

    const controller = new AbortController();
    abortControllerRef.current = controller;

    try {
      const token = localStorage.getItem("access_token");
      const response = await fetch(`${API_BASE_URL}/chat/conversations/${convId}/messages?stream=1`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({ content: regenerate ? "" : textToSend, regenerate }),
        signal: controller.signal,
      });

      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.message || "Unable to stream the response.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let finishedEvent = null;

      while (true) {
        const { value, done } = await reader.read();
        buffer += decoder.decode(value || new Uint8Array(), { stream: !done });
        const events = buffer.split(/\r?\n\r?\n/);
        buffer = events.pop() || "";

        for (const rawEvent of events) {
          const line = rawEvent.split(/\r?\n/).find((part) => part.startsWith("data: "));
          if (!line) continue;
          const event = JSON.parse(line.slice(6));
          if (event.type === "status") {
            setStreamStatus(event.status || "Thinking...");
          } else if (event.type === "token") {
            setStreamStatus("");
            setActiveConv((prev) => ({
              ...prev,
              messages: (prev?.messages || []).map((message) =>
                message.id === streamingMessageId
                  ? { ...message, content: `${message.content || ""}${event.content}` }
                  : message
              ),
            }));
          } else if (event.type === "error") {
            throw new Error(event.message);
          } else if (event.type === "done") {
            finishedEvent = event;
          }
        }
        if (done) break;
      }

      if (finishedEvent?.conversation) {
        setActiveConv(finishedEvent.conversation);
        setTitleDraft(finishedEvent.conversation.title);
      }

      if (finishedEvent?.created_quizzes?.length > 0 && finishedEvent?.assistant_message?.id) {
        setMessageQuizzes((prev) => ({
          ...prev,
          [finishedEvent.assistant_message.id]: finishedEvent.created_quizzes,
        }));
        api
          .get("/quizzes")
          .then((qRes) => setQuizzes(qRes.data.quizzes || []))
          .catch(() => {});
      }

      const listRes = await api.get("/chat/conversations");
      setConversations(listRes.data.conversations || []);
    } catch (err) {
      if (err.name === "AbortError") {
        // User stopped streaming; sync from DB if anything saved
        const refreshed = await api.get(`/chat/conversations/${convId}`).catch(() => null);
        if (refreshed?.data?.conversation) {
          setActiveConv(refreshed.data.conversation);
        }
      } else {
        showError(err.message, true);
        const refreshed = await api.get(`/chat/conversations/${convId}`).catch(() => null);
        if (refreshed?.data?.conversation) {
          setActiveConv(refreshed.data.conversation);
        }
      }
    } finally {
      abortControllerRef.current = null;
      setSending(false);
      setStreamStatus("");
    }
  };

  const uploadSingleFile = async (file) => {
    if (!file) return;
    setUploading(true);
    setErrorBanner(null);
    try {
      const formData = new FormData();
      formData.append("file", file);
      await api.post("/documents/upload", formData, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      const res = await api.get("/documents");
      setDocuments(res.data.documents || []);
    } catch (err) {
      showError(err.message, false);
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    await uploadSingleFile(file);
  };

  const handleDrop = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    const file = e.dataTransfer?.files?.[0];
    if (file) {
      await uploadSingleFile(file);
    }
  };

  const handleRetryDocument = async (docId) => {
    setErrorBanner(null);
    try {
      const { data } = await api.post(`/documents/${docId}/retry`);
      setDocuments((prev) => prev.map((d) => (d.id === docId ? data.document : d)));
    } catch (err) {
      showError(err.message, false);
    }
  };

  const handleDeleteDocument = async (docId) => {
    try {
      await api.delete(`/documents/${docId}`);
      setDocuments((prev) => prev.filter((d) => d.id !== docId));
    } catch (err) {
      showError(err.message, false);
    }
  };

  const handleGenerateQuiz = async (e) => {
    e.preventDefault();
    setGeneratingQuiz(true);
    setQuizResult(null);
    setAnswers({});
    setQuizError("");
    try {
      const payload = {
        topic: quizForm.topic,
        document_id: quizForm.document_id ? Number(quizForm.document_id) : null,
        quiz_type: quizForm.quiz_type,
        difficulty: quizForm.difficulty,
        num_questions: Number(quizForm.num_questions) || 5,
      };
      const { data } = await api.post("/quizzes/generate", payload);
      setActiveQuiz(data.quiz);
      const qList = await api.get("/quizzes");
      setQuizzes(qList.data.quizzes || []);
    } catch (err) {
      setQuizError(err.message);
    } finally {
      setGeneratingQuiz(false);
    }
  };

  const handleSubmitQuiz = async (submissionToken) => {
    if (!activeQuiz || submittingQuiz) return;
    setSubmittingQuiz(true);
    setQuizError("");
    try {
      const { data } = await api.post(`/quizzes/${activeQuiz.id}/submit`, {
        answers,
        submission_token: submissionToken,
      });
      setQuizResult(data.attempt);
      setActiveQuiz(data.quiz);
      const qList = await api.get("/quizzes");
      setQuizzes(qList.data.quizzes || []);
    } catch (err) {
      setQuizError(err.message);
    } finally {
      setSubmittingQuiz(false);
    }
  };

  const handleSelectQuiz = async (quizId) => {
    setQuizError("");
    try {
      const res = await api.get(`/quizzes/${quizId}`);
      const latestAttempt = res.data.attempts?.[0] || null;
      setActiveQuiz(res.data.quiz);
      setQuizResult(latestAttempt);
      if (latestAttempt?.responses) {
        const restored = {};
        for (const r of latestAttempt.responses) {
          restored[r.question_id] = r.user_answer;
        }
        setAnswers(restored);
      } else {
        setAnswers({});
      }
      setShowQuizModal(true);
    } catch (err) {
      setQuizError(err.message);
    }
  };

  const handleDeleteQuiz = async (quizId) => {
    try {
      await api.delete(`/quizzes/${quizId}`);
      setQuizzes((prev) => prev.filter((q) => q.id !== quizId));
    } catch (err) {
      setQuizError(err.message);
    }
  };

  const handleAskTutorAboutMistakes = (quizTitle, missedConcepts) => {
    setShowQuizModal(false);
    const prompt = `I just completed the quiz "${quizTitle}" and missed questions on: ${missedConcepts.join(
      ", "
    )}. Please explain these concepts clearly with examples and highlight common pitfalls.`;
    handleSendMessage(prompt, false);
  };

  const handleCopy = async (msgId, text) => {
    try {
      await navigator.clipboard.writeText(text || "");
      setCopiedId(msgId);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      // ignore
    }
  };

  const readyDocCount = documents.filter((d) => d.status === "ready").length;
  const firstName = (user?.name || "Student").split(/\s+/)[0];

  return (
    <AppShell
      conversations={conversations}
      activeConversationId={activeConv?.id}
      onSelectConversation={handleSelectConversation}
      onNewConversation={handleCreateConversation}
      onDeleteConversation={handleDeleteConversation}
      documents={documents}
      onRetryDocument={handleRetryDocument}
      onDeleteDocument={handleDeleteDocument}
      onOpenQuizModal={() => {
        setQuizError("");
        setShowQuizModal(true);
      }}
      onQuickGeneralQuestion={() => {
        setInput("Explain a core concept with a clear step-by-step example: ");
        textareaRef.current?.focus();
      }}
    >
      <div
        className="flex-1 flex flex-col h-[calc(100vh-57px)] lg:h-screen relative"
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget)) {
            setDragActive(false);
          }
        }}
        onDrop={handleDrop}
      >
        {/* Drag-and-drop overlay */}
        {dragActive && (
          <div className="absolute inset-0 z-40 bg-blue-950/80 backdrop-blur-md border-2 border-dashed border-blue-400 flex flex-col items-center justify-center gap-3 pointer-events-none animate-fade-in">
            <div className="h-14 w-14 rounded-2xl bg-blue-600/30 border border-blue-400/50 flex items-center justify-center text-blue-300">
              <UploadCloud size={28} />
            </div>
            <p className="font-editorial text-2xl text-white">Drop your study file to index</p>
            <p className="text-xs text-blue-200">PDF, PPT, PPTX, DOCX, TXT, PNG, JPG, JPEG</p>
          </div>
        )}

        {/* Top Header Bar */}
        <header className="border-b border-white/10 bg-[#0a0e17]/90 backdrop-blur-md px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-2.5 min-w-0">
            {activeConv ? (
              editingTitle ? (
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    handleRenameConversation();
                  }}
                  className="flex items-center gap-2"
                >
                  <input
                    autoFocus
                    value={titleDraft}
                    onChange={(e) => setTitleDraft(e.target.value)}
                    onKeyDown={(e) => e.key === "Escape" && setEditingTitle(false)}
                    className="px-2.5 py-1 text-sm rounded-lg bg-[#06080d] border border-blue-500 outline-none text-white"
                  />
                  <button
                    type="submit"
                    className="px-2.5 py-1 text-xs rounded-lg bg-blue-600 text-white hover:bg-blue-500"
                  >
                    Save
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditingTitle(false)}
                    className="px-2 py-1 text-xs text-slate-400 hover:text-white"
                  >
                    Cancel
                  </button>
                </form>
              ) : (
                <>
                  <h1 className="font-editorial text-2xl text-white truncate">{activeConv.title}</h1>
                  <button
                    type="button"
                    onClick={() => {
                      setTitleDraft(activeConv.title);
                      setEditingTitle(true);
                    }}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/[0.06] transition-colors"
                    title="Rename session"
                  >
                    <Edit3 size={14} />
                  </button>
                </>
              )
            ) : (
              <h1 className="font-editorial text-2xl text-white">Study Workspace</h1>
            )}

            {readyDocCount > 0 && (
              <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] border border-emerald-500/35 bg-emerald-500/10 text-emerald-300">
                <BookOpen size={11} />
                <span>{readyDocCount} indexed</span>
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.ppt,.pptx,.docx,.txt,.png,.jpg,.jpeg"
              onChange={handleFileUpload}
              className="hidden"
            />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={uploading}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium border border-white/10 bg-[#0d1320] text-slate-200 hover:border-blue-500/50 transition-colors disabled:opacity-50"
            >
              {uploading ? (
                <Loader2 size={14} className="animate-spin text-blue-400" />
              ) : (
                <FileUp size={14} className="text-blue-400" />
              )}
              <span>{uploading ? "Uploading..." : "Upload Notes"}</span>
            </button>

            <button
              type="button"
              onClick={() => {
                setQuizError("");
                setShowQuizModal(true);
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-medium bg-gradient-to-r from-blue-600 to-indigo-600 text-white hover:from-blue-500 hover:to-indigo-500 blue-glow transition-all"
            >
              <Sparkles size={14} />
              <span>Quiz Studio</span>
            </button>
          </div>
        </header>

        {/* Document Quick Strip */}
        {documents.length > 0 && (
          <div className="border-b border-white/[0.07] bg-[#080b12] px-5 py-2 flex items-center gap-2 overflow-x-auto text-xs shrink-0">
            <span className="text-[11px] text-slate-500 uppercase tracking-wider shrink-0">Materials:</span>
            {documents.map((d) => (
              <div
                key={d.id}
                className="inline-flex items-center gap-2 px-2.5 py-1 rounded-lg border border-white/10 bg-[#0d121d] text-slate-300 shrink-0"
              >
                <button
                  type="button"
                  onClick={() => {
                    if (d.status === "ready") {
                      setInput(`Summarize the key concepts and formulas from "${d.filename}".`);
                      textareaRef.current?.focus();
                    }
                  }}
                  title={d.status === "ready" ? "Click to ask about this document" : d.error_message || d.status}
                  className="inline-flex items-center gap-1.5 hover:text-white transition-colors"
                >
                  <FileText size={12} className="text-blue-400" />
                  <span className="max-w-[160px] truncate">{d.filename}</span>
                </button>
                <span
                  className={`text-[10px] uppercase font-medium ${
                    d.status === "ready"
                      ? "text-emerald-400"
                      : d.status === "failed"
                      ? "text-rose-400"
                      : "text-blue-400"
                  }`}
                >
                  {d.status}
                </span>
                {d.status === "failed" && (
                  <button
                    type="button"
                    onClick={() => handleRetryDocument(d.id)}
                    className="text-amber-300 hover:text-amber-200"
                    title="Retry processing"
                  >
                    <RefreshCw size={11} />
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => handleDeleteDocument(d.id)}
                  className="text-slate-500 hover:text-rose-400"
                  title="Delete document"
                >
                  <Trash2 size={12} />
                </button>
              </div>
            ))}
          </div>
        )}

        {/* Contextual Error Banner */}
        {errorBanner && (
          <div className="mx-5 mt-3 px-4 py-2.5 rounded-xl border border-rose-500/40 bg-rose-950/30 text-xs text-rose-200 flex items-center justify-between gap-3 shrink-0">
            <div className="flex items-center gap-2 min-w-0">
              <AlertCircle size={14} className="text-rose-400 shrink-0" />
              <span className="truncate">{errorBanner.message}</span>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              {errorBanner.retryChat && activeConv?.messages?.some((m) => m.role === "user") && (
                <button
                  type="button"
                  onClick={() => handleSendMessage(null, true)}
                  className="px-2.5 py-1 rounded-lg border border-rose-400/50 text-rose-100 hover:bg-rose-900/40"
                >
                  Retry
                </button>
              )}
              <button
                type="button"
                onClick={() => setErrorBanner(null)}
                className="p-1 text-rose-300 hover:text-white"
                aria-label="Dismiss error"
              >
                <X size={13} />
              </button>
            </div>
          </div>
        )}

        {/* Messages Feed */}
        <div ref={messagesContainerRef} className="flex-1 overflow-y-auto px-4 sm:px-6 py-6 space-y-5">
          {!activeConv || (activeConv.messages || []).length === 0 ? (
            <div className="max-w-2xl mx-auto my-8 sm:my-14 rounded-2xl glass-panel p-7 sm:p-9 text-center space-y-5 animate-fade-in">
              <div className="h-12 w-12 rounded-2xl bg-blue-600/20 border border-blue-500/40 flex items-center justify-center mx-auto text-blue-400">
                <Sparkles size={22} />
              </div>
              <div className="space-y-2">
                <h2 className="font-editorial text-3xl text-white">
                  Ready to study, {firstName}?
                </h2>
                <p className="text-sm text-slate-400 max-w-lg mx-auto leading-relaxed">
                  Drop lecture PDFs, slide decks, or handwritten notes anywhere here, ask deep follow-up questions with
                  citations, or launch an adaptive quiz.
                </p>
              </div>
              <div className="grid sm:grid-cols-2 gap-2.5 pt-2 text-left">
                {[
                  {
                    title: "Deep Concept Walkthrough",
                    prompt: "Explain gradient descent step by step with intuition and equations",
                  },
                  {
                    title: "Summarize Uploaded Notes",
                    prompt: "Summarize key concepts and definitions from my uploaded documents",
                  },
                  {
                    title: "Instant Practice Quiz",
                    prompt: "Create a 5-question MCQ quiz on my uploaded study materials",
                  },
                  {
                    title: "Find Knowledge Gaps",
                    prompt: "Analyze my weak concepts and recommend what I should revise next",
                  },
                ].map((item) => (
                  <button
                    key={item.title}
                    type="button"
                    onClick={() => handleSendMessage(item.prompt, false)}
                    className="p-3.5 rounded-xl border border-white/10 bg-[#080c15] hover:border-blue-500/60 hover:bg-blue-950/20 transition-all text-left group"
                  >
                    <div className="text-xs font-semibold text-blue-300 group-hover:text-blue-200">
                      {item.title}
                    </div>
                    <div className="text-xs text-slate-400 mt-1 line-clamp-2">{item.prompt}</div>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            (activeConv.messages || []).map((m, idx) => {
              const msgs = activeConv.messages || [];
              const isLastAssistant = m.role === "assistant" && idx === msgs.length - 1;
              const isStreamingThis = m.status === "streaming";
              const createdForMsg = messageQuizzes[m.id] || [];

              return (
                <div
                  key={m.id}
                  className={`max-w-4xl mx-auto rounded-2xl border p-4 sm:p-5 transition-colors ${
                    m.role === "user"
                      ? "border-blue-500/25 bg-[#0d1424]"
                      : m.status === "failed"
                      ? "border-rose-500/40 bg-rose-950/20"
                      : "border-white/10 bg-[#0a0f1a]"
                  }`}
                >
                  <div className="flex items-center justify-between text-[11px] uppercase tracking-wider text-slate-400 mb-2.5">
                    <div className="flex items-center gap-2">
                      {m.role === "assistant" ? (
                        <img
                          src="/assets/knova-logo.png"
                          alt="Knova"
                          className="h-5 w-5 rounded-full object-cover"
                        />
                      ) : null}
                      <span className={m.role === "user" ? "text-blue-400 font-semibold" : "text-slate-200 font-semibold"}>
                        {m.role === "user" ? firstName : "Knova Tutor"}
                      </span>
                      {isStreamingThis && streamStatus && (
                        <span className="inline-flex items-center gap-1.5 normal-case tracking-normal px-2 py-0.5 rounded-full bg-blue-500/15 border border-blue-500/30 text-blue-300 text-[11px]">
                          <Loader2 size={11} className="animate-spin" />
                          <span>{streamStatus}</span>
                        </span>
                      )}
                    </div>

                    {m.role === "assistant" && m.status === "completed" && (
                      <div className="flex items-center gap-3">
                        <button
                          type="button"
                          onClick={() => handleCopy(m.id, m.content)}
                          className="inline-flex items-center gap-1 text-slate-400 hover:text-white transition-colors"
                        >
                          {copiedId === m.id ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
                          <span>{copiedId === m.id ? "Copied" : "Copy"}</span>
                        </button>
                        {isLastAssistant && !sending && (
                          <button
                            type="button"
                            onClick={() => handleSendMessage(null, true)}
                            className="inline-flex items-center gap-1 text-slate-400 hover:text-blue-400 transition-colors"
                          >
                            <RotateCcw size={12} />
                            <span>Regenerate</span>
                          </button>
                        )}
                      </div>
                    )}
                  </div>

                  {m.status === "failed" ? (
                    <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-rose-200">
                      <span>{m.error_detail || "Response failed."}</span>
                      <button
                        type="button"
                        onClick={() => handleSendMessage(null, true)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-rose-500/50 bg-rose-950/40 text-white hover:bg-rose-900/50"
                      >
                        <RefreshCw size={12} /> Retry Turn
                      </button>
                    </div>
                  ) : m.role === "user" ? (
                    <div className="text-sm text-slate-100 whitespace-pre-wrap leading-relaxed">
                      {m.content}
                    </div>
                  ) : (
                    <div>
                      {m.content ? (
                        <MarkdownRenderer content={m.content} />
                      ) : (
                        <div className="flex items-center gap-2 text-xs text-blue-300 py-1">
                          <Loader2 size={14} className="animate-spin" />
                          <span>{streamStatus || "Synthesizing response..."}</span>
                        </div>
                      )}
                      {isStreamingThis && m.content && <span className="typing-caret" aria-hidden="true" />}
                    </div>
                  )}

                  {/* Interactive Quiz Card when generated via chat tool */}
                  {createdForMsg.length > 0 && (
                    <div className="mt-4 pt-3 border-t border-white/10 flex flex-wrap gap-2.5">
                      {createdForMsg.map((qz) => (
                        <button
                          key={qz.id}
                          type="button"
                          onClick={() => handleSelectQuiz(qz.id)}
                          className="inline-flex items-center gap-2.5 px-4 py-2.5 rounded-xl border border-blue-500/50 bg-blue-600/15 hover:bg-blue-600/25 text-xs text-white transition-all"
                        >
                          <Sparkles size={14} className="text-blue-400" />
                          <span>
                            Open Quiz: <strong>{qz.title}</strong> ({qz.question_count} Qs · {qz.difficulty})
                          </span>
                        </button>
                      ))}
                    </div>
                  )}

                  {/* Grounded Citations */}
                  {Array.isArray(m.citations) && m.citations.length > 0 && (
                    <div className="mt-4 pt-3 border-t border-white/10 flex flex-wrap items-center gap-2">
                      <span className="text-[11px] text-slate-500 uppercase tracking-wider mr-1">Sources:</span>
                      {m.citations.map((c, cIdx) =>
                        c.type === "web" && c.url ? (
                          <a
                            key={cIdx}
                            href={c.url}
                            target="_blank"
                            rel="noreferrer"
                            className="px-2.5 py-1 rounded-lg text-xs border border-blue-500/40 bg-blue-950/25 text-blue-300 hover:border-blue-400 transition-colors"
                          >
                            {c.title} ({c.site || "Web"})
                          </a>
                        ) : (
                          <span
                            key={cIdx}
                            className="px-2.5 py-1 rounded-lg text-xs border border-white/10 bg-[#060910] text-slate-300"
                          >
                            {c.document_name}
                            {c.page_number ? ` · p.${c.page_number}` : ""}
                            {c.section ? ` · ${c.section}` : ""}
                          </span>
                        )
                      )}
                    </div>
                  )}
                </div>
              );
            })
          )}
          <div ref={messagesEndRef} />
        </div>

        {/* Composer */}
        <div className="border-t border-white/10 bg-[#0a0e17]/95 backdrop-blur-md px-4 sm:px-6 py-3.5 shrink-0">
          <div className="max-w-4xl mx-auto space-y-2">
            {/* Quick Follow-up Chips */}
            {activeConv && (activeConv.messages || []).length > 0 && !sending && (
              <div className="flex items-center gap-1.5 overflow-x-auto pb-0.5 text-[11px]">
                {[
                  "Simplify that with an intuitive analogy",
                  "Give me a worked example",
                  "Quiz me on this concept",
                  "Check my weak areas",
                ].map((chip) => (
                  <button
                    key={chip}
                    type="button"
                    onClick={() => handleSendMessage(chip, false)}
                    className="px-2.5 py-1 rounded-full border border-white/10 bg-[#070a12] text-slate-300 hover:border-blue-500/50 hover:text-white shrink-0 transition-colors"
                  >
                    {chip}
                  </button>
                ))}
              </div>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSendMessage(null, false);
              }}
              className="flex items-end gap-2"
            >
              <button
                type="button"
                onClick={handleCreateConversation}
                disabled={sending}
                className="p-3 rounded-xl border border-white/10 bg-[#06080d] text-slate-300 hover:border-blue-500/50 hover:text-white transition-colors shrink-0 disabled:opacity-40"
                title="New study session"
              >
                <Plus size={16} />
              </button>

              <textarea
                ref={textareaRef}
                rows={1}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleSendMessage(null, false);
                  }
                }}
                placeholder="Ask about your notes, request equations or comparisons, or generate a quiz... (Shift+Enter for newline)"
                className="flex-1 resize-none px-4 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white placeholder:text-slate-500 leading-relaxed max-h-40"
              />

              {sending ? (
                <button
                  type="button"
                  onClick={handleStopStreaming}
                  className="px-4 py-3 rounded-xl text-xs font-medium border border-rose-500/50 bg-rose-950/40 text-rose-200 hover:bg-rose-900/50 flex items-center gap-1.5 shrink-0 transition-colors"
                >
                  <Square size={13} fill="currentColor" />
                  <span>Stop</span>
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={!input.trim()}
                  className="px-4 py-3 rounded-xl text-xs font-medium bg-gradient-to-r from-blue-600 to-indigo-600 text-white hover:from-blue-500 hover:to-indigo-500 disabled:opacity-40 flex items-center gap-1.5 blue-glow shrink-0 transition-all"
                >
                  <Send size={14} />
                  <span>Send</span>
                </button>
              )}
            </form>
          </div>
        </div>
      </div>

      {/* Centered Glass Quiz Studio Modal */}
      <QuizStudioModal
        open={showQuizModal}
        onClose={() => {
          setShowQuizModal(false);
          if (searchParams.get("quiz") === "1") {
            navigate("/workspace", { replace: true });
          }
        }}
        documents={documents}
        quizzes={quizzes}
        activeQuiz={activeQuiz}
        setActiveQuiz={setActiveQuiz}
        quizResult={quizResult}
        setQuizResult={setQuizResult}
        answers={answers}
        setAnswers={setAnswers}
        quizForm={quizForm}
        setQuizForm={setQuizForm}
        generatingQuiz={generatingQuiz}
        submittingQuiz={submittingQuiz}
        onGenerateQuiz={handleGenerateQuiz}
        onSubmitQuiz={handleSubmitQuiz}
        onSelectQuiz={handleSelectQuiz}
        onDeleteQuiz={handleDeleteQuiz}
        onAskTutorAboutMistakes={handleAskTutorAboutMistakes}
        errorMsg={quizError}
      />
    </AppShell>
  );
}

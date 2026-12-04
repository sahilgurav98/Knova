// frontend/src/pages/LandingPage.jsx
import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BookOpen,
  Brain,
  CheckCircle2,
  FileText,
  Layers,
  LineChart,
  Sparkles,
  Target,
  UploadCloud,
} from "lucide-react";

const PHRASES = [
  "Illuminate what you don’t know yet.",
  "Turn scattered notes into clear mastery.",
  "Learn with evidence, curiosity, and momentum.",
];

const SHOWCASE_TABS = {
  rag: {
    label: "Cited RAG",
    question: "What does Chapter 3 say about backpropagation?",
    badge: "Grounded in ML_Textbook_Notes.pdf",
    answer:
      "Backpropagation applies the chain rule of calculus backward through each layer to compute gradients of the loss with respect to weights, enabling efficient gradient descent updates.",
    citations: [
      "ML_Textbook_Notes.pdf · p.42 · Sec 3.2",
      "Lecture_04_Slides.pptx · Slide 14",
    ],
  },
  quiz: {
    label: "Rubric Grading",
    question: "Explain why vanishing gradients occur with sigmoid activations.",
    badge: "AI Rubric Evaluation · 92%",
    answer:
      "Sigmoid squashes inputs so its maximum derivative is 0.25. Multiplying factors < 0.25 across deep layers shrinks early-layer gradients exponentially toward zero.",
    citations: ["Key point matched: Derivative bound (0.25)", "Key point matched: Chain rule decay"],
  },
  gaps: {
    label: "Gap Radar",
    question: "Where should I focus before Friday's exam?",
    badge: "Adaptive Mastery Engine",
    bars: [
      { name: "Eigenvalues & SVD", pct: 44, color: "bg-rose-500", tag: "Priority Gap" },
      { name: "Regularization (L1/L2)", pct: 63, color: "bg-amber-400", tag: "Developing" },
      { name: "Gradient Descent", pct: 89, color: "bg-emerald-400", tag: "Strong" },
    ],
  },
};

export default function LandingPage() {
  const [demoTab, setDemoTab] = useState("rag");
  const [typedText, setTypedText] = useState("");
  const [phraseIndex, setPhraseIndex] = useState(0);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    const phrase = PHRASES[phraseIndex];
    const delay = deleting ? 30 : 62;
    const timer = setTimeout(() => {
      if (!deleting && typedText === phrase) {
        setDeleting(true);
      } else if (deleting && typedText === "") {
        setDeleting(false);
        setPhraseIndex((index) => (index + 1) % PHRASES.length);
      } else {
        setTypedText(deleting ? phrase.slice(0, typedText.length - 1) : phrase.slice(0, typedText.length + 1));
      }
    }, typedText === phrase && !deleting ? 1900 : delay);
    return () => clearTimeout(timer);
  }, [typedText, deleting, phraseIndex]);

  const activeScenario = SHOWCASE_TABS[demoTab];

  return (
    <div className="min-h-screen bg-[#06080d] text-white flex flex-col relative overflow-x-hidden">
      <div className="pointer-events-none fixed inset-0 bg-grid-subtle opacity-45" />

      {/* Sticky Glass Header */}
      <header className="sticky top-0 z-30 border-b border-white/10 bg-[#06080d]/80 backdrop-blur-xl">
        <div className="max-w-6xl w-full mx-auto px-6 py-4 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5">
            <img src="/assets/knova-logo.png" alt="Knova" className="h-9 w-9 object-cover rounded-full brand-logo" />
            <div>
              <span className="font-editorial text-2xl tracking-tight text-white leading-none block">Knova</span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-7 text-xs text-slate-300">
            <a href="#capabilities" className="hover:text-white transition-colors">Capabilities</a>
            <a href="#workflow" className="hover:text-white transition-colors">How it works</a>
          </nav>

          <div className="flex items-center gap-2.5">
            <Link
              to="/login"
              className="px-4 py-2 rounded-xl text-xs font-medium border border-white/15 text-slate-200 hover:border-blue-400/60 hover:text-white transition-colors"
            >
              Sign In
            </Link>
            <Link
              to="/register"
              className="px-4 py-2 rounded-xl text-xs font-medium bg-gradient-to-r from-blue-600 to-indigo-600 text-white hover:from-blue-500 hover:to-indigo-500 blue-glow transition-all"
            >
              Get Started
            </Link>
          </div>
        </div>
      </header>

      <main className="relative z-10 max-w-6xl w-full mx-auto px-6 py-14 sm:py-20 space-y-24 flex-1">
        {/* Hero */}
        <section className="grid lg:grid-cols-12 gap-10 lg:gap-12 items-center">
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full border border-blue-500/30 bg-blue-500/10 text-[11px] uppercase tracking-[0.16em] text-blue-300">
              <Sparkles size={12} />
              <span>Grounded RAG · Adaptive Quizzes · Mastery Radar</span>
            </div>

            <h1 className="font-editorial text-5xl sm:text-6xl leading-[1.05] text-white min-h-[2.2em]">
              {typedText}
              <span className="typing-caret" aria-hidden="true" />
            </h1>

            <p className="text-slate-300 text-base sm:text-lg leading-relaxed max-w-2xl">
              Upload PDFs, slide decks, Word docs, and handwritten note photos. Study with an AI tutor that cites exact
              pages, generates tailored quizzes, grades theoretical answers by rubric, and pinpoints what to revise next.
            </p>

            <div className="pt-1 flex flex-wrap gap-3">
              <Link
                to="/register"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl text-sm font-medium bg-gradient-to-r from-blue-600 to-indigo-600 text-white hover:from-blue-500 hover:to-indigo-500 blue-glow transition-all"
              >
                <span>Start Studying Free</span>
                <ArrowRight size={16} />
              </Link>
              <Link
                to="/login"
                className="inline-flex items-center gap-2 px-6 py-3 rounded-xl text-sm font-medium border border-white/15 bg-white/[0.03] text-slate-200 hover:border-blue-400/60 hover:text-white transition-colors"
              >
                <span>Open Workspace</span>
              </Link>
            </div>

            <blockquote className="pt-4 border-l-2 border-blue-500/60 pl-4 text-sm italic text-slate-400 max-w-xl">
              “The greatest enemy of knowledge is not ignorance, it is the illusion of knowledge.”
              <footer className="mt-1.5 text-xs not-italic text-blue-300">— Daniel J. Boorstin</footer>
            </blockquote>
          </div>

          {/* Interactive Product Preview */}
          <div className="lg:col-span-5">
            <div className="rounded-2xl glass-panel panel-glow overflow-hidden">
              <div className="flex items-center justify-between border-b border-white/10 bg-[#080c15] px-4 py-3">
                <div className="flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-rose-500/70" />
                  <span className="h-2.5 w-2.5 rounded-full bg-amber-400/70" />
                  <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/70" />
                </div>
                <div className="flex items-center gap-1 rounded-lg bg-[#05070c] p-0.5 border border-white/10">
                  {Object.entries(SHOWCASE_TABS).map(([key, item]) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setDemoTab(key)}
                      className={`px-2.5 py-1 rounded-md text-[11px] font-medium transition-colors ${
                        demoTab === key
                          ? "bg-blue-600 text-white"
                          : "text-slate-400 hover:text-white"
                      }`}
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="p-5 space-y-4 min-h-[320px] flex flex-col justify-between">
                <div className="space-y-3.5 animate-fade-in" key={demoTab}>
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-medium px-2.5 py-1 rounded-full border border-blue-500/35 bg-blue-500/10 text-blue-300">
                      {activeScenario.badge}
                    </span>
                  </div>

                  <div className="rounded-xl border border-white/10 bg-[#0d1424] px-3.5 py-2.5 text-xs text-slate-200">
                    <span className="text-blue-400 font-semibold mr-1.5">You:</span>
                    {activeScenario.question}
                  </div>

                  {activeScenario.answer && (
                    <div className="rounded-xl border border-white/10 bg-[#080c16] p-3.5 space-y-3">
                      <p className="text-xs text-slate-200 leading-relaxed">{activeScenario.answer}</p>
                      <div className="flex flex-wrap gap-1.5 pt-2 border-t border-white/10">
                        {activeScenario.citations.map((cit) => (
                          <span
                            key={cit}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md border border-blue-500/30 bg-blue-950/30 text-[10px] text-blue-200"
                          >
                            <CheckCircle2 size={10} className="text-blue-400" />
                            {cit}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}

                  {activeScenario.bars && (
                    <div className="rounded-xl border border-white/10 bg-[#080c16] p-3.5 space-y-3">
                      {activeScenario.bars.map((bar) => (
                        <div key={bar.name} className="space-y-1">
                          <div className="flex items-center justify-between text-xs">
                            <span className="text-slate-200 font-medium">{bar.name}</span>
                            <span className="text-[11px] text-slate-400">
                              {bar.tag} · <strong className="text-white">{bar.pct}%</strong>
                            </span>
                          </div>
                          <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                            <div className={`h-full rounded-full ${bar.color}`} style={{ width: `${bar.pct}%` }} />
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="pt-2 border-t border-white/10 flex items-center justify-between text-[11px] text-slate-400">
                  <span>Live workspace capabilities</span>
                  <Link to="/register" className="text-blue-400 hover:text-blue-300 inline-flex items-center gap-1">
                    Try it now <ArrowRight size={11} />
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Capabilities Bento Grid */}
        <section id="capabilities" className="space-y-6">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs uppercase tracking-[0.2em] text-blue-400">Core Engine</p>
              <h2 className="font-editorial text-3xl sm:text-4xl text-white mt-1">
                Built for deep comprehension, not surface summaries.
              </h2>
            </div>
          </div>

          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              {
                icon: FileText,
                title: "Multimodal Ingestion",
                desc: "Extracts text, equations, tables, and diagrams from PDFs, PPTX, DOCX, TXT, and handwritten note photos.",
              },
              {
                icon: BookOpen,
                title: "Page-Cited RAG",
                desc: "Retrieves strictly from your indexed documents with verifiable document, page, and section references.",
              },
              {
                icon: Brain,
                title: "Rubric Quiz Studio",
                desc: "Generates MCQ, theoretical, and mixed quizzes with instant rubric grading and missing key-point feedback.",
              },
              {
                icon: LineChart,
                title: "Mastery & Gap Radar",
                desc: "Tracks concept mastery across attempts, detects recurring mistakes, and recommends prerequisites to revise.",
              },
            ].map((f) => {
              const Icon = f.icon;
              return (
                <div
                  key={f.title}
                  className="rounded-2xl glass-card p-6 space-y-3 hover:border-blue-500/40 transition-colors"
                >
                  <div className="h-10 w-10 rounded-xl bg-blue-500/10 border border-blue-500/30 flex items-center justify-center text-blue-400">
                    <Icon size={18} />
                  </div>
                  <h3 className="font-editorial text-2xl text-white">{f.title}</h3>
                  <p className="text-xs text-slate-400 leading-relaxed">{f.desc}</p>
                </div>
              );
            })}
          </div>
        </section>

        {/* 3-Step Workflow */}
        <section id="workflow" className="rounded-2xl glass-panel p-6 sm:p-10 space-y-8">
          <div>
            <p className="text-xs uppercase tracking-[0.2em] text-blue-400">Study Loop</p>
            <h2 className="font-editorial text-3xl text-white mt-1">From raw lecture slides to exam readiness</h2>
          </div>

          <div className="grid md:grid-cols-3 gap-6">
            {[
              {
                step: "01",
                icon: UploadCloud,
                title: "Drop your study materials",
                desc: "Upload textbooks, lecture decks, or phone snapshots of whiteboard notes. Knova chunks, OCRs, and indexes them privately.",
              },
              {
                step: "02",
                icon: Layers,
                title: "Interrogate & practice",
                desc: "Ask follow-ups tailored to your education level and explanation style, or launch an adaptive quiz from any document.",
              },
              {
                step: "03",
                icon: Target,
                title: "Close every knowledge gap",
                desc: "Review rubric feedback, inspect weak concepts on your mastery dashboard, and drill targeted practice quizzes.",
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.step} className="rounded-xl border border-white/10 bg-[#060910] p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="font-mono text-xs text-blue-400">{item.step}</span>
                    <Icon size={16} className="text-slate-400" />
                  </div>
                  <h3 className="text-base font-semibold text-white">{item.title}</h3>
                  <p className="text-xs text-slate-400 leading-relaxed">{item.desc}</p>
                </div>
              );
            })}
          </div>
        </section>
      </main>

      <footer className="relative z-10 border-t border-white/10 px-6 py-5 text-xs text-slate-500 max-w-6xl w-full mx-auto flex flex-wrap items-center justify-between gap-2">
        <span>Knova · Illuminate what you don’t know yet.</span>
        <span>Adaptive AI Study Workspace</span>
      </footer>
    </div>
  );
}

// frontend/src/pages/AuthPage.jsx
import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Eye, EyeOff, Sparkles } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export default function AuthPage({ initialMode = "login" }) {
  const [mode, setMode] = useState(initialMode);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const { login, register } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    setMode(initialMode);
    setError("");
  }, [initialMode]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (mode === "register" && password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }
    setSubmitting(true);
    try {
      if (mode === "register") {
        await register(name, email, password);
        navigate("/onboarding");
      } else {
        await login(email, password);
        navigate("/workspace");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#06080d] text-white grid lg:grid-cols-12 relative">
      {/* Left Brand Showcase */}
      <div className="hidden lg:flex lg:col-span-5 border-r border-white/10 bg-[#080c15] p-10 flex-col justify-between relative overflow-hidden">
        <div className="pointer-events-none absolute inset-0 bg-grid-subtle opacity-40" />
        <div className="relative z-10 space-y-6">
          <Link to="/" className="inline-flex items-center gap-2.5">
            <img src="/assets/knova-logo.png" alt="Knova" className="h-9 w-9 object-cover rounded-full brand-logo" />
            <span className="font-editorial text-2xl text-white">Knova</span>
          </Link>

          <div className="pt-8 space-y-4">
            <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full border border-blue-500/30 bg-blue-500/10 text-[11px] text-blue-300">
              <Sparkles size={12} />
              <span>Private Adaptive Study OS</span>
            </div>
            <h2 className="font-editorial text-4xl leading-tight text-white">
              Study with citations, adaptive quizzes, and clear mastery signals.
            </h2>
            <p className="text-sm text-slate-400 leading-relaxed">
              Your documents, conversations, and quiz analytics stay isolated in your own learning workspace.
            </p>
          </div>

          <ul className="space-y-3 pt-4 text-xs text-slate-300">
            {[
              "Upload PDFs, PPTX, DOCX, and handwritten note images",
              "Page-level citations & LaTeX math explanations",
              "Rubric-graded theoretical quizzes & weak-area tracking",
            ].map((item) => (
              <li key={item} className="flex items-center gap-2.5">
                <CheckCircle2 size={15} className="text-blue-400 shrink-0" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        <blockquote className="relative z-10 border-l-2 border-blue-500/50 pl-4 text-xs italic text-slate-400">
          “The greatest enemy of knowledge is not ignorance, it is the illusion of knowledge.”
          <footer className="mt-1 not-italic text-blue-300">— Daniel J. Boorstin</footer>
        </blockquote>
      </div>

      {/* Right Auth Form */}
      <div className="lg:col-span-7 flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-md rounded-2xl glass-panel panel-glow p-7 sm:p-8 space-y-6 animate-fade-in">
          <div className="space-y-2">
            <Link to="/" className="inline-flex items-center gap-1.5 text-xs text-blue-400 hover:text-blue-300">
              <ArrowLeft size={13} />
              <span>Back to home</span>
            </Link>

            <div className="flex items-center justify-between pt-1">
              <h1 className="font-editorial text-3xl text-white">
                {mode === "register" ? "Create Student Account" : "Welcome Back"}
              </h1>
            </div>
            <p className="text-xs text-slate-400">
              {mode === "register"
                ? "Set up your private study environment and learning profile."
                : "Sign in to access your documents, sessions, quizzes, and mastery stats."}
            </p>
          </div>

          {/* Mode Toggle Pills */}
          <div className="grid grid-cols-2 rounded-xl bg-[#06080d] p-1 border border-white/10 text-xs">
            <button
              type="button"
              onClick={() => {
                setMode("login");
                setError("");
              }}
              className={`py-2 rounded-lg font-medium transition-colors ${
                mode === "login" ? "bg-blue-600 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setMode("register");
                setError("");
              }}
              className={`py-2 rounded-lg font-medium transition-colors ${
                mode === "register" ? "bg-blue-600 text-white" : "text-slate-400 hover:text-white"
              }`}
            >
              Create Account
            </button>
          </div>

          {error && (
            <div className="p-3 rounded-xl border border-rose-500/50 bg-rose-950/30 text-xs text-rose-200">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1.5">Full Name</label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white placeholder:text-slate-500"
                  placeholder="Aarav Sharma"
                />
              </div>
            )}

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Email Address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3.5 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white placeholder:text-slate-500"
                placeholder="student@university.edu"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full pl-3.5 pr-10 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white placeholder:text-slate-500"
                  placeholder="At least 8 characters"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="absolute right-3 top-2.5 text-slate-400 hover:text-white"
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full py-2.5 rounded-xl text-sm font-medium bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-500 hover:to-indigo-500 disabled:opacity-50 blue-glow transition-all"
            >
              {submitting ? "Please wait..." : mode === "register" ? "Create Account & Continue" : "Sign In to Workspace"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}

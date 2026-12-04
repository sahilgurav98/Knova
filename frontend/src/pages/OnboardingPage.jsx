// frontend/src/pages/OnboardingPage.jsx
import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Check, Sparkles } from "lucide-react";
import AppShell from "../components/layout/AppShell";
import { useAuth } from "../context/AuthContext";
import api from "../services/api";

const EDUCATION_PRESETS = [
  "High School / AP",
  "Undergraduate (B.Tech / B.S.)",
  "Graduate / Masters",
  "Self-Taught / Competitive Exams",
];

const STYLE_PRESETS = [
  "Clear, step-by-step with intuition and examples",
  "Concise bullet points for quick exam revision",
  "Visual analogies first, then formal math",
  "Socratic Q&A — guide me with hints",
];

const SUBJECT_CHIPS = [
  "Machine Learning",
  "Data Structures & Algorithms",
  "Operating Systems",
  "Linear Algebra",
  "Calculus",
  "Database Systems",
  "Computer Networks",
];

export default function OnboardingPage() {
  const { profile, setProfile } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    education_level: "",
    subjects: "",
    learning_goals: "",
    explanation_style: "Clear, step-by-step with intuition and examples",
    extra_notes: "",
  });
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    if (profile) {
      setForm({
        education_level: profile.education_level || "",
        subjects: profile.subjects || "",
        learning_goals: profile.learning_goals || "",
        explanation_style: profile.explanation_style || "Clear, step-by-step with intuition and examples",
        extra_notes: profile.extra_notes || "",
      });
    }
  }, [profile]);

  const toggleSubjectChip = (subject) => {
    const existing = form.subjects
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const exists = existing.some((s) => s.toLowerCase() === subject.toLowerCase());
    const next = exists
      ? existing.filter((s) => s.toLowerCase() !== subject.toLowerCase())
      : [...existing, subject];
    setForm({ ...form, subjects: next.join(", ") });
  };

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setStatusMsg("");
    setErrorMsg("");
    try {
      const { data } = await api.put("/profile", form);
      setProfile(data.profile);
      setStatusMsg("Learning profile saved.");
      navigate("/workspace");
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell>
      <div className="max-w-3xl w-full mx-auto p-6 sm:p-10 space-y-6 animate-fade-in">
        <div className="space-y-1.5">
          <div className="inline-flex items-center gap-1.5 text-xs uppercase tracking-wider text-blue-400">
            <Sparkles size={13} />
            <span>Tutor Personalization</span>
          </div>
          <h1 className="font-editorial text-4xl text-white">Student Learning Profile</h1>
          <p className="text-sm text-slate-400">
            Tell Knova how you learn best so every explanation, analogy, and quiz matches your background.
          </p>
        </div>

        {statusMsg && (
          <div className="p-3.5 rounded-xl border border-emerald-500/40 bg-emerald-950/30 text-xs text-emerald-200">
            {statusMsg}
          </div>
        )}
        {errorMsg && (
          <div className="p-3.5 rounded-xl border border-rose-500/40 bg-rose-950/30 text-xs text-rose-200">
            {errorMsg}
          </div>
        )}

        <form onSubmit={handleSave} className="rounded-2xl glass-panel p-6 sm:p-7 space-y-5">
          {/* Education Level */}
          <div className="space-y-2">
            <label className="block text-xs font-medium text-slate-300">Education Level</label>
            <div className="flex flex-wrap gap-1.5">
              {EDUCATION_PRESETS.map((preset) => (
                <button
                  key={preset}
                  type="button"
                  onClick={() => setForm({ ...form, education_level: preset })}
                  className={`px-2.5 py-1 rounded-lg text-xs border transition-colors ${
                    form.education_level === preset
                      ? "border-blue-500 bg-blue-600/20 text-white"
                      : "border-white/10 bg-[#06080d] text-slate-300 hover:border-white/25"
                  }`}
                >
                  {preset}
                </button>
              ))}
            </div>
            <input
              type="text"
              value={form.education_level}
              onChange={(e) => setForm({ ...form, education_level: e.target.value })}
              placeholder="e.g., Undergraduate B.Tech CS, High School AP, Graduate"
              className="w-full px-3.5 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white placeholder:text-slate-500"
            />
          </div>

          {/* Subjects */}
          <div className="space-y-2">
            <label className="block text-xs font-medium text-slate-300">Subjects &amp; Focus Areas</label>
            <div className="flex flex-wrap gap-1.5">
              {SUBJECT_CHIPS.map((sub) => {
                const active = form.subjects.toLowerCase().includes(sub.toLowerCase());
                return (
                  <button
                    key={sub}
                    type="button"
                    onClick={() => toggleSubjectChip(sub)}
                    className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs border transition-colors ${
                      active
                        ? "border-blue-500 bg-blue-600/20 text-blue-200"
                        : "border-white/10 bg-[#06080d] text-slate-300 hover:border-white/25"
                    }`}
                  >
                    {active && <Check size={11} className="text-blue-400" />}
                    <span>{sub}</span>
                  </button>
                );
              })}
            </div>
            <input
              type="text"
              value={form.subjects}
              onChange={(e) => setForm({ ...form, subjects: e.target.value })}
              placeholder="e.g., Machine Learning, Operating Systems, Calculus"
              className="w-full px-3.5 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white placeholder:text-slate-500"
            />
          </div>

          {/* Learning Goals */}
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Learning Goals</label>
            <textarea
              rows={2}
              value={form.learning_goals}
              onChange={(e) => setForm({ ...form, learning_goals: e.target.value })}
              placeholder="e.g., Prepare for semester exams, build strong intuition on derivations"
              className="w-full px-3.5 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white placeholder:text-slate-500"
            />
          </div>

          {/* Explanation Style */}
          <div className="space-y-2">
            <label className="block text-xs font-medium text-slate-300">Preferred Explanation Style</label>
            <div className="grid sm:grid-cols-2 gap-2">
              {STYLE_PRESETS.map((style) => (
                <button
                  key={style}
                  type="button"
                  onClick={() => setForm({ ...form, explanation_style: style })}
                  className={`text-left px-3 py-2 rounded-xl text-xs border transition-colors ${
                    form.explanation_style === style
                      ? "border-blue-500 bg-blue-600/20 text-white"
                      : "border-white/10 bg-[#06080d] text-slate-300 hover:border-white/25"
                  }`}
                >
                  {style}
                </button>
              ))}
            </div>
            <input
              type="text"
              value={form.explanation_style}
              onChange={(e) => setForm({ ...form, explanation_style: e.target.value })}
              placeholder="Or type a custom explanation style..."
              className="w-full px-3.5 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white placeholder:text-slate-500"
            />
          </div>

          {/* Extra Notes */}
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Additional Context</label>
            <textarea
              rows={3}
              value={form.extra_notes}
              onChange={(e) => setForm({ ...form, extra_notes: e.target.value })}
              placeholder="Anything else your tutor should keep in mind (e.g., exam dates, weak math topics)..."
              className="w-full px-3.5 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white placeholder:text-slate-500"
            />
          </div>

          <div className="flex items-center justify-end gap-3 pt-3 border-t border-white/10">
            <button
              type="button"
              onClick={() => navigate("/workspace")}
              className="px-4 py-2 rounded-xl text-xs border border-white/15 text-slate-300 hover:border-white/30 hover:text-white transition-colors"
            >
              Skip for now
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2.5 rounded-xl text-xs font-medium bg-gradient-to-r from-blue-600 to-indigo-600 text-white hover:from-blue-500 hover:to-indigo-500 disabled:opacity-50 blue-glow transition-all"
            >
              {saving ? "Saving..." : "Save & Open Workspace"}
            </button>
          </div>
        </form>
      </div>
    </AppShell>
  );
}

// frontend/src/pages/AnalyticsPage.jsx
import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Award,
  BookOpenCheck,
  Flame,
  MessageSquarePlus,
  Sparkles,
  Target,
  TrendingUp,
} from "lucide-react";
import AppShell from "../components/layout/AppShell";
import api from "../services/api";

function getBarColor(score) {
  if (score >= 70) return "#10b981";
  if (score >= 40) return "#f59e0b";
  return "#f43f5e";
}

function ChartTooltip({ active, payload, label, suffix = "" }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-xl border border-white/15 bg-[#080c15]/95 backdrop-blur-md px-3.5 py-2.5 text-xs shadow-xl">
      <div className="font-medium text-white mb-1">{label}</div>
      {payload.map((entry, idx) => (
        <div key={idx} className="text-blue-300">
          {entry.name}: <strong className="text-white">{entry.value}{suffix}</strong>
        </div>
      ))}
    </div>
  );
}

export default function AnalyticsPage() {
  const navigate = useNavigate();
  const [overview, setOverview] = useState(null);
  const [scores, setScores] = useState([]);
  const [mastery, setMastery] = useState({ concepts: [], distribution: [] });
  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    const load = async () => {
      try {
        const [ovRes, scRes, maRes, recRes] = await Promise.all([
          api.get("/analytics/overview"),
          api.get("/analytics/scores"),
          api.get("/analytics/mastery"),
          api.get("/analytics/recommendations"),
        ]);
        setOverview(ovRes.data);
        setScores(scRes.data.scores || []);
        setMastery(maRes.data || { concepts: [], distribution: [] });
        setRecommendations(recRes.data.recommendations || []);
      } catch (err) {
        setErrorMsg(err.message);
      } finally {
        setLoading(false);
      }
    };
    load();
  }, []);

  const kpiCards = overview
    ? [
        {
          label: "Quizzes Created",
          value: overview.total_quizzes,
          icon: BookOpenCheck,
          accent: "text-blue-400 bg-blue-500/10 border-blue-500/30",
        },
        {
          label: "Attempts Completed",
          value: overview.total_attempts,
          icon: Flame,
          accent: "text-cyan-400 bg-cyan-500/10 border-cyan-500/30",
        },
        {
          label: "Average Score",
          value: `${overview.average_score}%`,
          icon: TrendingUp,
          accent: "text-indigo-400 bg-indigo-500/10 border-indigo-500/30",
        },
        {
          label: "Personal Best",
          value: `${overview.highest_score}%`,
          icon: Award,
          accent: "text-emerald-400 bg-emerald-500/10 border-emerald-500/30",
        },
      ]
    : [];

  return (
    <AppShell>
      <div className="max-w-6xl w-full mx-auto p-6 sm:p-8 space-y-7 animate-fade-in">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-[0.18em] text-blue-400">Adaptive Progress</p>
            <h1 className="font-editorial text-4xl text-white mt-1">Performance &amp; Mastery Radar</h1>
          </div>
          <button
            type="button"
            onClick={() => navigate("/workspace?quiz=1")}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-medium bg-gradient-to-r from-blue-600 to-indigo-600 text-white hover:from-blue-500 hover:to-indigo-500 blue-glow transition-all"
          >
            <Sparkles size={14} />
            <span>Take Practice Quiz</span>
          </button>
        </div>

        {errorMsg && (
          <div className="p-3.5 rounded-xl border border-rose-500/40 bg-rose-950/30 text-xs text-rose-200">
            {errorMsg}
          </div>
        )}

        {loading ? (
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="h-24 rounded-2xl glass-card animate-pulse" />
            ))}
          </div>
        ) : (
          overview && (
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {kpiCards.map((card) => {
                const Icon = card.icon;
                return (
                  <div key={card.label} className="rounded-2xl glass-card p-4 sm:p-5 flex items-center justify-between gap-3">
                    <div>
                      <div className="text-xs text-slate-400">{card.label}</div>
                      <div className="text-2xl sm:text-3xl font-bold text-white mt-1">{card.value}</div>
                    </div>
                    <div className={`h-10 w-10 rounded-xl border flex items-center justify-center shrink-0 ${card.accent}`}>
                      <Icon size={18} />
                    </div>
                  </div>
                );
              })}
            </div>
          )
        )}

        <div className="grid lg:grid-cols-2 gap-6">
          {/* Score Over Time */}
          <div className="rounded-2xl glass-panel p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-editorial text-2xl text-white">Score Progression</h2>
              <span className="text-[11px] text-slate-400">{scores.length} attempts</span>
            </div>
            {scores.length === 0 ? (
              <div className="h-64 flex flex-col items-center justify-center text-center border border-dashed border-white/10 rounded-xl p-6 space-y-2">
                <p className="text-sm text-slate-300">No quiz attempts recorded yet.</p>
                <p className="text-xs text-slate-500">Complete a quiz in the Workspace to track your score curve.</p>
              </div>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={scores}>
                    <defs>
                      <linearGradient id="scoreGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.38} />
                        <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid stroke="rgba(148,163,184,0.1)" strokeDasharray="3 3" />
                    <XAxis dataKey="submitted_at" stroke="#64748b" fontSize={11} />
                    <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
                    <Tooltip content={<ChartTooltip suffix="%" />} />
                    <Area
                      type="monotone"
                      dataKey="score"
                      name="Score"
                      stroke="#3b82f6"
                      strokeWidth={2.5}
                      fill="url(#scoreGradient)"
                      dot={{ r: 3.5, fill: "#60a5fa" }}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          {/* Concept Mastery */}
          <div className="rounded-2xl glass-panel p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-editorial text-2xl text-white">Concept Mastery</h2>
              <div className="flex items-center gap-2 text-[10px] text-slate-400">
                <span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-rose-500" />Gap</span>
                <span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-amber-500" />Developing</span>
                <span className="inline-flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-emerald-500" />Strong</span>
              </div>
            </div>
            {(mastery.concepts || []).length === 0 ? (
              <div className="h-64 flex flex-col items-center justify-center text-center border border-dashed border-white/10 rounded-xl p-6 space-y-2">
                <p className="text-sm text-slate-300">Concept mastery builds automatically.</p>
                <p className="text-xs text-slate-500">Every graded question updates your concept-level proficiency.</p>
              </div>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={mastery.concepts || []}>
                    <CartesianGrid stroke="rgba(148,163,184,0.1)" strokeDasharray="3 3" />
                    <XAxis dataKey="concept_name" stroke="#64748b" fontSize={11} />
                    <YAxis domain={[0, 100]} stroke="#64748b" fontSize={11} />
                    <Tooltip content={<ChartTooltip suffix="%" />} />
                    <Bar dataKey="mastery_score" name="Mastery" radius={[6, 6, 0, 0]}>
                      {(mastery.concepts || []).map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={getBarColor(entry.mastery_score)} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>
        </div>

        <div className="grid lg:grid-cols-2 gap-6">
          {/* Distribution */}
          <div className="rounded-2xl glass-panel p-5 space-y-3">
            <h2 className="font-editorial text-2xl text-white">Mastery Distribution</h2>
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={mastery.distribution || []}>
                  <CartesianGrid stroke="rgba(148,163,184,0.1)" strokeDasharray="3 3" />
                  <XAxis dataKey="range" stroke="#64748b" fontSize={11} />
                  <YAxis allowDecimals={false} stroke="#64748b" fontSize={11} />
                  <Tooltip content={<ChartTooltip suffix=" concepts" />} />
                  <Bar dataKey="count" name="Concepts" radius={[6, 6, 0, 0]}>
                    {(mastery.distribution || []).map((entry, idx) => (
                      <Cell
                        key={entry.range}
                        fill={idx === 0 ? "#f43f5e" : idx === 1 ? "#f59e0b" : "#10b981"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Actionable Recommendations */}
          <div className="rounded-2xl glass-panel p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-editorial text-2xl text-white">Priority Study Actions</h2>
              <Target size={16} className="text-blue-400" />
            </div>

            <div className="space-y-3 max-h-60 overflow-y-auto pr-1">
              {recommendations.map((rec, idx) => (
                <div
                  key={idx}
                  className="p-3.5 rounded-xl border border-white/10 bg-[#070a12] space-y-2.5"
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-semibold text-white">{rec.concept}</span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${
                        rec.mastery_score < 40
                          ? "bg-rose-500/15 text-rose-300"
                          : "bg-amber-500/15 text-amber-300"
                      }`}
                    >
                      {rec.mastery_score}% mastery · {rec.mistake_count} mistakes
                    </span>
                  </div>

                  <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className={`h-full rounded-full ${
                        rec.mastery_score < 40 ? "bg-rose-500" : "bg-amber-400"
                      }`}
                      style={{ width: `${Math.max(4, rec.mastery_score)}%` }}
                    />
                  </div>

                  <p className="text-xs text-slate-300 leading-relaxed">{rec.recommended_action}</p>

                  <div className="flex flex-wrap gap-2 pt-0.5">
                    <button
                      type="button"
                      onClick={() =>
                        navigate(`/workspace?quiz=1&topic=${encodeURIComponent(rec.concept)}`)
                      }
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-medium bg-blue-600/20 border border-blue-500/40 text-blue-200 hover:bg-blue-600/30 transition-colors"
                    >
                      <Sparkles size={11} />
                      <span>Practice Quiz</span>
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        navigate(
                          `/workspace?ask=${encodeURIComponent(
                            `Help me master "${rec.concept}". Explain the core intuition and common mistakes.`
                          )}`
                        )
                      }
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] border border-white/10 text-slate-300 hover:border-white/25 hover:text-white transition-colors"
                    >
                      <MessageSquarePlus size={11} />
                      <span>Review with Tutor</span>
                    </button>
                  </div>
                </div>
              ))}

              {recommendations.length === 0 && (
                <div className="h-48 flex flex-col items-center justify-center text-center border border-dashed border-white/10 rounded-xl p-5">
                  <p className="text-xs text-slate-300">
                    No weak-concept gaps detected yet. Complete quizzes to receive tailored revision targets.
                  </p>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}

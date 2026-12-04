// frontend/src/components/QuizStudioModal.jsx
import React, { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  HelpCircle,
  History,
  MessageSquarePlus,
  RotateCcw,
  Sparkles,
  Trash2,
  X,
  XCircle,
} from "lucide-react";

function createSubmissionToken(quizId) {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `sub_${quizId}_${crypto.randomUUID()}`;
  }
  return `sub_${quizId}_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

export default function QuizStudioModal({
  open,
  onClose,
  documents = [],
  quizzes = [],
  activeQuiz,
  setActiveQuiz,
  quizResult,
  setQuizResult,
  answers,
  setAnswers,
  quizForm,
  setQuizForm,
  generatingQuiz,
  submittingQuiz,
  onGenerateQuiz,
  onSubmitQuiz,
  onSelectQuiz,
  onDeleteQuiz,
  onAskTutorAboutMistakes,
  errorMsg,
}) {
  const [tab, setTab] = useState("create");
  const [attemptToken, setAttemptToken] = useState(() =>
    activeQuiz ? createSubmissionToken(activeQuiz.id) : ""
  );

  useEffect(() => {
    if (activeQuiz?.id) {
      setAttemptToken(createSubmissionToken(activeQuiz.id));
    }
  }, [activeQuiz?.id]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  const responseByQuestionId = useMemo(() => {
    const map = {};
    for (const resp of quizResult?.responses || []) {
      map[resp.question_id] = resp;
    }
    return map;
  }, [quizResult]);

  if (!open) return null;

  const readyDocs = documents.filter((d) => d.status === "ready");
  const totalQuestions = activeQuiz?.questions?.length || 0;
  const answeredCount = (activeQuiz?.questions || []).filter((q) =>
    String(answers[q.id] || "").trim().length > 0
  ).length;
  const progressPct = totalQuestions > 0 ? Math.round((answeredCount / totalQuestions) * 100) : 0;

  const handleRetake = () => {
    setQuizResult(null);
    setAnswers({});
    if (activeQuiz?.id) {
      setAttemptToken(createSubmissionToken(activeQuiz.id));
    }
  };

  const handleResetToCreate = () => {
    setActiveQuiz(null);
    setQuizResult(null);
    setAnswers({});
    setTab("create");
  };

  const missedConcepts = (quizResult?.responses || [])
    .filter((r) => !r.is_correct)
    .map((r) => r.concept_name)
    .filter((v, i, a) => v && a.indexOf(v) === i);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-3 sm:p-6 animate-fade-in"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        className="w-full max-w-4xl max-h-[90vh] flex flex-col rounded-2xl glass-panel panel-glow overflow-hidden"
        onMouseDown={(e) => e.stopPropagation()}
      >
        {/* Modal Header */}
        <div className="shrink-0 flex items-center justify-between gap-3 border-b border-white/10 bg-[#090d16]/90 px-5 py-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="h-9 w-9 rounded-xl bg-blue-600/20 border border-blue-500/40 flex items-center justify-center text-blue-400 shrink-0">
              <Sparkles size={17} />
            </div>
            <div className="min-w-0">
              <h2 className="font-editorial text-2xl text-white leading-none">Quiz Studio</h2>
              <p className="text-xs text-slate-400 mt-1 truncate">
                Adaptive MCQ &amp; rubric-graded theoretical practice
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {!activeQuiz && (
              <div className="flex items-center rounded-lg border border-white/10 bg-[#06080d] p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setTab("create")}
                  className={`px-3 py-1.5 rounded-md font-medium transition-colors ${
                    tab === "create"
                      ? "bg-blue-600 text-white"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  Create New
                </button>
                <button
                  type="button"
                  onClick={() => setTab("history")}
                  className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md font-medium transition-colors ${
                    tab === "history"
                      ? "bg-blue-600 text-white"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  <History size={13} />
                  <span>History ({quizzes.length})</span>
                </button>
              </div>
            )}
            <button
              type="button"
              onClick={onClose}
              className="p-2 rounded-lg border border-white/10 text-slate-400 hover:text-white hover:border-white/25 transition-colors"
              title="Close Quiz Studio"
            >
              <X size={16} />
            </button>
          </div>
        </div>

        {/* Body */}
        <div className="flex-auto min-h-0 overflow-y-auto p-5 sm:p-6 space-y-5">
          {errorMsg && (
            <div className="flex items-center gap-2.5 rounded-xl border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-xs text-rose-200">
              <AlertCircle size={15} className="text-rose-400 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {!activeQuiz ? (
            tab === "create" ? (
              <form onSubmit={onGenerateQuiz} className="space-y-5">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">
                    Topic, Concept, or Chapter
                  </label>
                  <input
                    type="text"
                    required
                    value={quizForm.topic}
                    onChange={(e) => setQuizForm({ ...quizForm, topic: e.target.value })}
                    placeholder="e.g., Scaled Dot-Product Attention, Gradient Descent, B-Trees"
                    className="w-full px-3.5 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white placeholder:text-slate-500"
                  />
                  {readyDocs.length > 0 && (
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <span className="text-[11px] text-slate-500">Quick fill from docs:</span>
                      {readyDocs.slice(0, 3).map((d) => (
                        <button
                          key={d.id}
                          type="button"
                          onClick={() =>
                            setQuizForm({
                              ...quizForm,
                              document_id: String(d.id),
                              topic: quizForm.topic || d.filename.replace(/\.[^.]+$/, ""),
                            })
                          }
                          className="px-2 py-0.5 text-[11px] rounded-md border border-blue-500/30 bg-blue-950/30 text-blue-300 hover:border-blue-400 transition-colors"
                        >
                          {d.filename}
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
                  <div className="sm:col-span-2 lg:col-span-1">
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">
                      Source Material
                    </label>
                    <select
                      value={quizForm.document_id}
                      onChange={(e) => setQuizForm({ ...quizForm, document_id: e.target.value })}
                      className="w-full px-3 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-slate-100"
                    >
                      <option value="">General Knowledge</option>
                      {readyDocs.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.filename}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">
                      Question Format
                    </label>
                    <select
                      value={quizForm.quiz_type}
                      onChange={(e) => setQuizForm({ ...quizForm, quiz_type: e.target.value })}
                      className="w-full px-3 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-slate-100"
                    >
                      <option value="mcq">Multiple Choice (MCQ)</option>
                      <option value="theoretical">Theoretical (Rubric)</option>
                      <option value="mixed">Mixed (MCQ + Theory)</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">
                      Difficulty
                    </label>
                    <select
                      value={quizForm.difficulty}
                      onChange={(e) => setQuizForm({ ...quizForm, difficulty: e.target.value })}
                      className="w-full px-3 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-slate-100"
                    >
                      <option value="easy">Easy (Foundations)</option>
                      <option value="medium">Medium (Applied)</option>
                      <option value="hard">Hard (Deep Mastery)</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-medium text-slate-300 mb-1.5">
                      Questions (1–15)
                    </label>
                    <input
                      type="number"
                      min={1}
                      max={15}
                      value={quizForm.num_questions}
                      onChange={(e) => setQuizForm({ ...quizForm, num_questions: e.target.value })}
                      className="w-full px-3 py-2.5 text-sm rounded-xl bg-[#06080d] border border-white/10 focus:border-blue-500 outline-none text-white"
                    />
                  </div>
                </div>

                <div className="flex items-center justify-between gap-3 pt-2 border-t border-white/10">
                  <p className="text-xs text-slate-400">
                    Results automatically update your concept mastery &amp; weak-area radar.
                  </p>
                  <button
                    type="submit"
                    disabled={generatingQuiz}
                    className="inline-flex items-center gap-2 px-5 py-2.5 text-sm font-medium rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white hover:from-blue-500 hover:to-indigo-500 disabled:opacity-50 blue-glow transition-all"
                  >
                    <Sparkles size={15} />
                    <span>{generatingQuiz ? "Generating Quiz..." : "Generate Quiz"}</span>
                  </button>
                </div>
              </form>
            ) : (
              <div className="space-y-2.5">
                {quizzes.length === 0 ? (
                  <div className="text-center py-12 border border-dashed border-white/10 rounded-xl space-y-2">
                    <HelpCircle size={24} className="mx-auto text-slate-500" />
                    <p className="text-sm text-slate-300">No quizzes created yet.</p>
                    <button
                      type="button"
                      onClick={() => setTab("create")}
                      className="text-xs text-blue-400 hover:underline"
                    >
                      Generate your first adaptive quiz
                    </button>
                  </div>
                ) : (
                  quizzes.map((qz) => (
                    <div
                      key={qz.id}
                      className="flex items-center justify-between gap-3 px-4 py-3 rounded-xl border border-white/10 bg-[#070a12] hover:border-blue-500/50 transition-colors"
                    >
                      <button
                        type="button"
                        onClick={() => onSelectQuiz(qz.id)}
                        className="flex-1 text-left min-w-0"
                      >
                        <div className="text-sm font-medium text-white truncate">{qz.title}</div>
                        <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-400 mt-1">
                          <span className="uppercase text-blue-300">{qz.quiz_type}</span>
                          <span>·</span>
                          <span className="capitalize">{qz.difficulty}</span>
                          <span>·</span>
                          <span>{qz.question_count} questions</span>
                          {qz.document_name && (
                            <>
                              <span>·</span>
                              <span className="truncate max-w-[180px] text-slate-300">{qz.document_name}</span>
                            </>
                          )}
                        </div>
                      </button>

                      <div className="flex items-center gap-2 shrink-0">
                        <span
                          className={`px-2.5 py-1 rounded-full text-xs font-medium border ${
                            qz.latest_score === null
                              ? "border-slate-700 text-slate-400"
                              : qz.latest_score >= 70
                              ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                              : qz.latest_score >= 40
                              ? "border-amber-500/40 bg-amber-500/10 text-amber-300"
                              : "border-rose-500/40 bg-rose-500/10 text-rose-300"
                          }`}
                        >
                          {qz.latest_score !== null ? `${qz.latest_score}%` : "Not attempted"}
                        </span>
                        {onDeleteQuiz && (
                          <button
                            type="button"
                            onClick={() => onDeleteQuiz(qz.id)}
                            className="p-1.5 rounded-lg text-slate-500 hover:text-rose-400 hover:bg-rose-950/30 transition-colors"
                            title="Delete quiz"
                          >
                            <Trash2 size={14} />
                          </button>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            )
          ) : (
            <div className="space-y-5">
              {/* Active Quiz Header */}
              <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-white/10">
                <div>
                  <h3 className="font-editorial text-2xl text-white">{activeQuiz.title}</h3>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400 mt-1">
                    <span className="px-2 py-0.5 rounded-md bg-blue-500/10 border border-blue-500/30 text-blue-300 uppercase">
                      {activeQuiz.quiz_type}
                    </span>
                    <span className="px-2 py-0.5 rounded-md bg-slate-800 text-slate-300 capitalize">
                      {activeQuiz.difficulty}
                    </span>
                    <span>{activeQuiz.topic}</span>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  {quizResult && (
                    <button
                      type="button"
                      onClick={handleRetake}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs border border-blue-500/40 bg-blue-500/10 text-blue-200 hover:bg-blue-500/20 transition-colors"
                    >
                      <RotateCcw size={13} />
                      <span>Retake</span>
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={handleResetToCreate}
                    className="px-3 py-1.5 rounded-lg text-xs border border-white/10 text-slate-300 hover:text-white hover:border-white/25 transition-colors"
                  >
                    All Quizzes
                  </button>
                </div>
              </div>

              {/* Progress Bar (when taking quiz) */}
              {!quizResult && totalQuestions > 0 && (
                <div className="space-y-1.5">
                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span>Completion progress</span>
                    <span>
                      {answeredCount} of {totalQuestions} answered ({progressPct}%)
                    </span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-blue-500 to-cyan-400 transition-all duration-300"
                      style={{ width: `${progressPct}%` }}
                    />
                  </div>
                </div>
              )}

              {/* Graded Result Banner */}
              {quizResult && (
                <div className="rounded-2xl border border-blue-500/40 bg-gradient-to-br from-blue-950/40 via-[#0a1020] to-indigo-950/30 p-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-4">
                    <div>
                      <div className="text-xs uppercase tracking-wider text-blue-300">Attempt Graded</div>
                      <div className="text-3xl font-bold text-white mt-1">
                        {quizResult.score_percentage}%{" "}
                        <span className="text-sm font-normal text-slate-400">
                          ({quizResult.earned_points} / {quizResult.max_points} pts)
                        </span>
                      </div>
                    </div>

                    {missedConcepts.length > 0 && onAskTutorAboutMistakes && (
                      <button
                        type="button"
                        onClick={() => onAskTutorAboutMistakes(activeQuiz.title, missedConcepts)}
                        className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-medium bg-gradient-to-r from-blue-600 to-indigo-600 text-white hover:from-blue-500 hover:to-indigo-500 blue-glow transition-all"
                      >
                        <MessageSquarePlus size={14} />
                        <span>Review Missed Concepts with Knova</span>
                      </button>
                    )}
                  </div>

                  {quizResult.feedback_summary?.concept_breakdown && (
                    <div className="flex flex-wrap gap-2">
                      {Object.entries(quizResult.feedback_summary.concept_breakdown).map(([concept, pct]) => (
                        <span
                          key={concept}
                          className={`px-2.5 py-1 rounded-lg text-xs border ${
                            pct >= 70
                              ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-300"
                              : pct >= 40
                              ? "border-amber-500/35 bg-amber-500/10 text-amber-300"
                              : "border-rose-500/35 bg-rose-500/10 text-rose-300"
                          }`}
                        >
                          {concept}: {pct}%
                        </span>
                      ))}
                    </div>
                  )}

                  <p className="text-[11px] text-slate-400">{quizResult.ai_grading_disclaimer}</p>
                </div>
              )}

              {/* Questions */}
              <div className="space-y-4">
                {(activeQuiz.questions || []).map((q, i) => {
                  const resp = responseByQuestionId[q.id];
                  const isGraded = Boolean(quizResult);
                  return (
                    <div
                      key={q.id}
                      className={`rounded-xl border p-4 sm:p-5 space-y-3 ${
                        isGraded && resp
                          ? resp.is_correct
                            ? "border-emerald-500/35 bg-emerald-950/10"
                            : "border-rose-500/35 bg-rose-950/10"
                          : "border-white/10 bg-[#070a12]"
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <div className="flex items-center gap-2 text-blue-300 font-medium">
                          <span>Question {i + 1}</span>
                          <span className="text-slate-600">·</span>
                          <span className="text-slate-300">{q.concept_name}</span>
                          <span className="px-1.5 py-0.5 rounded bg-slate-800 text-[10px] uppercase text-slate-400">
                            {q.question_type}
                          </span>
                        </div>
                        {isGraded && resp && (
                          <span
                            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium ${
                              resp.is_correct
                                ? "bg-emerald-500/15 text-emerald-300"
                                : "bg-rose-500/15 text-rose-300"
                            }`}
                          >
                            {resp.is_correct ? <CheckCircle2 size={12} /> : <XCircle size={12} />}
                            {Math.round((resp.score_ratio || 0) * 100)}%
                          </span>
                        )}
                      </div>

                      <p className="text-sm text-white leading-relaxed">{q.prompt}</p>

                      {q.question_type === "mcq" ? (
                        <div className="grid gap-2">
                          {(q.options || []).map((opt, optIdx) => {
                            const letter = String.fromCharCode(65 + optIdx);
                            const selected = (answers[q.id] ?? resp?.user_answer) === opt;
                            const isCorrectOpt = isGraded && q.correct_answer === opt;
                            const isWrongSelected = isGraded && selected && !isCorrectOpt;

                            return (
                              <label
                                key={opt}
                                className={`relative flex items-center gap-3 rounded-xl border px-3.5 py-2.5 text-xs transition-all ${
                                  isGraded ? "cursor-default" : "cursor-pointer"
                                } ${
                                  isCorrectOpt
                                    ? "border-emerald-500/60 bg-emerald-500/15 text-emerald-100"
                                    : isWrongSelected
                                    ? "border-rose-500/60 bg-rose-500/15 text-rose-100"
                                    : selected
                                    ? "border-blue-500 bg-blue-600/15 text-white"
                                    : "border-white/10 bg-[#0b101b] text-slate-200 hover:border-white/25"
                                }`}
                              >
                                <input
                                  type="radio"
                                  name={`q_${q.id}`}
                                  className="sr-only"
                                  checked={Boolean(selected)}
                                  disabled={isGraded}
                                  onChange={() => setAnswers((prev) => ({ ...prev, [q.id]: opt }))}
                                />
                                <span
                                  className={`h-6 w-6 rounded-lg flex items-center justify-center text-[11px] font-semibold shrink-0 ${
                                    isCorrectOpt
                                      ? "bg-emerald-500 text-slate-950"
                                      : isWrongSelected
                                      ? "bg-rose-500 text-white"
                                      : selected
                                      ? "bg-blue-500 text-white"
                                      : "bg-slate-800 text-slate-400"
                                  }`}
                                >
                                  {letter}
                                </span>
                                <span className="flex-1">{opt}</span>
                              </label>
                            );
                          })}
                        </div>
                      ) : (
                        <textarea
                          rows={3}
                          disabled={isGraded}
                          value={isGraded && resp ? resp.user_answer : answers[q.id] || ""}
                          onChange={(e) => setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))}
                          placeholder="Write a clear, structured explanation covering key mechanisms..."
                          className="w-full px-3.5 py-2.5 text-xs rounded-xl bg-[#0b101b] border border-white/10 focus:border-blue-500 outline-none text-slate-100 placeholder:text-slate-500"
                        />
                      )}

                      {isGraded && (
                        <div className="pt-3 border-t border-white/10 space-y-2 text-xs">
                          {resp?.feedback && (
                            <p className="text-slate-200">
                              <strong className="text-blue-300">Feedback:</strong> {resp.feedback}
                            </p>
                          )}
                          {Array.isArray(resp?.missing_key_points) && resp.missing_key_points.length > 0 && (
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="text-amber-300 font-medium">Missing points:</span>
                              {resp.missing_key_points.map((pt, pIdx) => (
                                <span
                                  key={pIdx}
                                  className="px-2 py-0.5 rounded-md border border-amber-500/30 bg-amber-950/30 text-amber-200"
                                >
                                  {pt}
                                </span>
                              ))}
                            </div>
                          )}
                          {q.explanation && (
                            <p className="text-slate-400">
                              <strong className="text-slate-200">Explanation:</strong> {q.explanation}
                            </p>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>

              {!quizResult && (
                <div className="sticky bottom-0 pt-3 pb-1 bg-gradient-to-t from-[#0a0e17] via-[#0a0e17] to-transparent">
                  <button
                    type="button"
                    onClick={() => onSubmitQuiz(attemptToken)}
                    disabled={submittingQuiz}
                    className="w-full py-3 rounded-xl text-sm font-medium bg-gradient-to-r from-blue-600 to-indigo-600 text-white hover:from-blue-500 hover:to-indigo-500 disabled:opacity-50 blue-glow flex items-center justify-center gap-2 transition-all"
                  >
                    {submittingQuiz ? (
                      <>
                        <Clock size={15} className="animate-spin" />
                        <span>Evaluating Answers &amp; Updating Mastery...</span>
                      </>
                    ) : (
                      <span>Submit Quiz ({answeredCount}/{totalQuestions} answered)</span>
                    )}
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

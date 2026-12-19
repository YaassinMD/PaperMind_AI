import React, { useState, useEffect } from 'react';
import {
  GraduationCap,
  CheckCircle2,
  XCircle,
  ArrowRight,
  RotateCcw,
  Loader2,
  AlertCircle,
  Award,
  BookOpen,
} from 'lucide-react';
import { api } from '../services/api';
import { Document, QuizResponse } from '../types';

export const QuizPage: React.FC = () => {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [selectedDocIds, setSelectedDocIds] = useState<string[]>([]);
  const [numQuestions, setNumQuestions] = useState<number>(5);
  const [difficulty, setDifficulty] = useState<'Easy' | 'Medium' | 'Hard'>('Medium');

  const [loading, setLoading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [quizData, setQuizData] = useState<QuizResponse | null>(null);

  // Quiz state
  const [currentIndex, setCurrentIndex] = useState<number>(0);
  const [selectedAnswer, setSelectedAnswer] = useState<string | null>(null);
  const [isAnswerSubmitted, setIsAnswerSubmitted] = useState<boolean>(false);
  const [userAnswers, setUserAnswers] = useState<
    { questionIdx: number; selected: string; isCorrect: boolean }[]
  >([]);
  const [quizFinished, setQuizFinished] = useState<boolean>(false);

  useEffect(() => {
    const loadDocs = async () => {
      try {
        const data = await api.getDocuments();
        const ready = data.filter((d) => d.status === 'ready');
        setDocuments(ready);
        if (ready.length > 0) {
          setSelectedDocIds([ready[0].id]);
        }
      } catch (err) {
        console.error(err);
      }
    };
    loadDocs();
  }, []);

  const handleStartQuiz = async () => {
    if (selectedDocIds.length === 0) {
      setErrorMsg('Please select at least one document for the quiz.');
      return;
    }

    setLoading(true);
    setErrorMsg(null);
    setQuizData(null);
    setCurrentIndex(0);
    setSelectedAnswer(null);
    setIsAnswerSubmitted(false);
    setUserAnswers([]);
    setQuizFinished(false);

    try {
      const response = await api.generateQuiz({
        document_ids: selectedDocIds,
        num_questions: numQuestions,
        difficulty: difficulty,
      });
      setQuizData(response);
    } catch (err: any) {
      const detail = err.response?.data?.detail || err.message || 'Quiz generation failed.';
      setErrorMsg(typeof detail === 'string' ? detail : JSON.stringify(detail));
    } finally {
      setLoading(false);
    }
  };

  const handleSelectOption = (option: string) => {
    if (isAnswerSubmitted) return;
    setSelectedAnswer(option);
  };

  const handleSubmitCurrentAnswer = () => {
    if (!selectedAnswer || !quizData) return;
    const currentQ = quizData.questions[currentIndex];
    const isCorrect =
      selectedAnswer.trim().toLowerCase() === currentQ.correct_answer.trim().toLowerCase() ||
      selectedAnswer.trim().startsWith(currentQ.correct_answer.trim()) ||
      currentQ.correct_answer.trim().startsWith(selectedAnswer.trim());

    setIsAnswerSubmitted(true);
    setUserAnswers((prev) => [
      ...prev,
      {
        questionIdx: currentIndex,
        selected: selectedAnswer,
        isCorrect,
      },
    ]);
  };

  const handleNextQuestion = () => {
    if (!quizData) return;
    if (currentIndex + 1 < quizData.questions.length) {
      setCurrentIndex((prev) => prev + 1);
      setSelectedAnswer(null);
      setIsAnswerSubmitted(false);
    } else {
      setQuizFinished(true);
    }
  };

  const toggleDocSelection = (id: string) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((d) => d !== id) : [...prev, id]
    );
  };

  const scoreCount = userAnswers.filter((a) => a.isCorrect).length;
  const totalCount = quizData?.questions.length || 0;
  const scorePercent = totalCount > 0 ? Math.round((scoreCount / totalCount) * 100) : 0;

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">
          Interactive Research Quiz
        </h1>
        <p className="text-sm text-slate-500">
          Generate multiple-choice assessments grounded directly in document passages with page citations.
        </p>
      </div>

      {/* Quiz Configuration Panel (when not actively taking quiz) */}
      {!quizData && (
        <div className="bg-white rounded-3xl border border-slate-200/90 p-6 shadow-sm space-y-6">
          <div className="space-y-3">
            <label className="text-xs font-bold text-slate-700 uppercase tracking-wider block">
              1. Select Source Documents ({selectedDocIds.length} selected)
            </label>
            <div className="flex flex-wrap gap-2">
              {documents.length === 0 ? (
                <p className="text-xs text-slate-400">No ready documents available to generate quiz.</p>
              ) : (
                documents.map((doc) => {
                  const isSelected = selectedDocIds.includes(doc.id);
                  return (
                    <button
                      key={doc.id}
                      onClick={() => toggleDocSelection(doc.id)}
                      className={`px-3 py-1.5 rounded-xl text-xs font-medium transition-all ${
                        isSelected
                          ? 'bg-brand-600 text-white shadow-sm font-semibold'
                          : 'bg-slate-50 border border-slate-200 text-slate-700 hover:bg-slate-100'
                      }`}
                    >
                      {doc.original_filename} ({doc.page_count}p)
                    </button>
                  );
                })
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2 border-t border-slate-100">
            {/* Number of Questions */}
            <div className="space-y-1.5">
              <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                2. Number of Questions
              </label>
              <select
                value={numQuestions}
                onChange={(e) => setNumQuestions(parseInt(e.target.value, 10))}
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs sm:text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value={3}>3 Questions (Quick Check)</option>
                <option value={5}>5 Questions (Standard)</option>
                <option value={10}>10 Questions (Comprehensive)</option>
              </select>
            </div>

            {/* Difficulty */}
            <div className="space-y-1.5">
              <label className="text-xs font-bold text-slate-700 uppercase tracking-wider">
                3. Difficulty Level
              </label>
              <select
                value={difficulty}
                onChange={(e) =>
                  setDifficulty(e.target.value as 'Easy' | 'Medium' | 'Hard')
                }
                className="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs sm:text-sm text-slate-800 focus:outline-none focus:ring-2 focus:ring-brand-500"
              >
                <option value="Easy">Easy (Recall & Core Objectives)</option>
                <option value="Medium">Medium (Application & Findings)</option>
                <option value="Hard">Hard (Deep Methodology & Nuances)</option>
              </select>
            </div>
          </div>

          {errorMsg && (
            <div className="p-3.5 bg-rose-50 border border-rose-200 rounded-xl flex items-start space-x-2.5 text-xs text-rose-700">
              <AlertCircle className="w-4 h-4 text-rose-500 flex-shrink-0 mt-0.5" />
              <span>{errorMsg}</span>
            </div>
          )}

          <button
            onClick={handleStartQuiz}
            disabled={selectedDocIds.length === 0 || loading}
            className="w-full sm:w-auto px-6 py-2.5 bg-brand-600 hover:bg-brand-700 text-white font-semibold text-xs sm:text-sm rounded-xl shadow-sm shadow-brand-600/20 transition-all flex items-center justify-center space-x-2 disabled:opacity-40"
          >
            {loading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Generating Grounded Assessment with Qwen 2.5...</span>
              </>
            ) : (
              <>
                <GraduationCap className="w-4 h-4" />
                <span>Generate Assessment</span>
              </>
            )}
          </button>
        </div>
      )}

      {/* Active One-Question-at-a-Time Interface */}
      {quizData && !quizFinished && (
        <div className="space-y-6 animate-in fade-in duration-300">
          {/* Progress Header */}
          <div className="bg-white p-5 rounded-2xl border border-slate-200/90 shadow-sm space-y-3">
            <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
              <span>
                Question {currentIndex + 1} of {quizData.questions.length}
              </span>
              <span className="px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700 font-mono">
                {difficulty} Difficulty
              </span>
            </div>

            {/* Visual Progress Bar */}
            <div className="w-full h-2 bg-slate-100 rounded-full overflow-hidden">
              <div
                className="h-full bg-brand-600 transition-all duration-300"
                style={{
                  width: `${((currentIndex + (isAnswerSubmitted ? 1 : 0)) / quizData.questions.length) * 100}%`,
                }}
              />
            </div>
          </div>

          {/* Question Card */}
          {(() => {
            const currentQ = quizData.questions[currentIndex];
            return (
              <div className="bg-white rounded-3xl border border-slate-200/90 p-6 sm:p-8 shadow-sm space-y-6">
                <div>
                  <div className="text-xs font-bold uppercase tracking-wider text-brand-600 mb-1">
                    Source: {currentQ.source_document} (Page {currentQ.page_number})
                  </div>
                  <h2 className="text-lg sm:text-xl font-bold text-slate-900 leading-snug">
                    {currentQ.question}
                  </h2>
                </div>

                {/* 4 Choices */}
                <div className="space-y-3">
                  {currentQ.options.map((option, idx) => {
                    const isSelected = selectedAnswer === option;
                    let style = 'bg-slate-50 border-slate-200/90 text-slate-800 hover:border-brand-300';

                    if (isAnswerSubmitted) {
                      const isOptionCorrect =
                        option.trim().toLowerCase() === currentQ.correct_answer.trim().toLowerCase() ||
                        option.trim().startsWith(currentQ.correct_answer.trim()) ||
                        currentQ.correct_answer.trim().startsWith(option.trim());

                      if (isOptionCorrect) {
                        style = 'bg-emerald-50 border-emerald-300 text-emerald-800 font-semibold';
                      } else if (isSelected) {
                        style = 'bg-rose-50 border-rose-300 text-rose-800 font-semibold';
                      } else {
                        style = 'bg-slate-50/60 border-slate-100 text-slate-400 opacity-60';
                      }
                    } else if (isSelected) {
                      style = 'bg-brand-50 border-brand-500 text-brand-900 font-semibold shadow-sm';
                    }

                    return (
                      <button
                        key={idx}
                        onClick={() => handleSelectOption(option)}
                        disabled={isAnswerSubmitted}
                        className={`w-full p-4 rounded-2xl border text-left text-xs sm:text-sm transition-all flex items-center justify-between ${style}`}
                      >
                        <div className="flex items-center space-x-3">
                          <span className="w-6 h-6 rounded-lg bg-white/80 border border-slate-200 flex items-center justify-center font-bold text-xs">
                            {String.fromCharCode(65 + idx)}
                          </span>
                          <span>{option}</span>
                        </div>

                        {isAnswerSubmitted && (
                          <div>
                            {option.trim().toLowerCase() === currentQ.correct_answer.trim().toLowerCase() ? (
                              <CheckCircle2 className="w-5 h-5 text-emerald-500" />
                            ) : isSelected ? (
                              <XCircle className="w-5 h-5 text-rose-500" />
                            ) : null}
                          </div>
                        )}
                      </button>
                    );
                  })}
                </div>

                {/* Explanation Card (Revealed after submission) */}
                {isAnswerSubmitted && (
                  <div className="p-4 bg-slate-50 border border-slate-200 rounded-2xl space-y-2 animate-in fade-in duration-200">
                    <div className="text-xs font-bold text-slate-700 uppercase tracking-wider flex items-center space-x-1.5">
                      <BookOpen className="w-4 h-4 text-brand-600" />
                      <span>Evidence & Explanation</span>
                    </div>
                    <p className="text-xs text-slate-600 leading-relaxed">
                      {currentQ.explanation}
                    </p>
                    <div className="text-[11px] font-mono text-brand-700 pt-1">
                      Verified Citation: {currentQ.source_document} &bull; Page {currentQ.page_number}
                    </div>
                  </div>
                )}

                {/* Bottom Action Button */}
                <div className="flex items-center justify-between pt-2">
                  <div className="text-xs text-slate-400">
                    {userAnswers.length} of {quizData.questions.length} answered
                  </div>

                  {!isAnswerSubmitted ? (
                    <button
                      onClick={handleSubmitCurrentAnswer}
                      disabled={!selectedAnswer}
                      className="px-6 py-2.5 bg-brand-600 hover:bg-brand-700 text-white text-xs sm:text-sm font-semibold rounded-xl shadow-sm transition-all disabled:opacity-40"
                    >
                      Submit Answer
                    </button>
                  ) : (
                    <button
                      onClick={handleNextQuestion}
                      className="inline-flex items-center space-x-1.5 px-6 py-2.5 bg-slate-900 hover:bg-slate-800 text-white text-xs sm:text-sm font-semibold rounded-xl shadow-sm transition-all"
                    >
                      <span>
                        {currentIndex + 1 < quizData.questions.length
                          ? 'Next Question'
                          : 'View Final Scorecard'}
                      </span>
                      <ArrowRight className="w-4 h-4" />
                    </button>
                  )}
                </div>
              </div>
            );
          })()}
        </div>
      )}

      {/* Quiz Completion & Scorecard */}
      {quizData && quizFinished && (
        <div className="bg-white rounded-3xl border border-slate-200/90 p-8 shadow-sm space-y-8 animate-in fade-in duration-300">
          <div className="text-center space-y-3 max-w-md mx-auto">
            <div className="w-16 h-16 rounded-3xl bg-brand-50 text-brand-600 flex items-center justify-center mx-auto shadow-inner">
              <Award className="w-8 h-8" />
            </div>
            <h2 className="text-2xl font-bold text-slate-900">Quiz Completed!</h2>
            <div className="text-4xl font-extrabold text-brand-600">{scorePercent}%</div>
            <p className="text-xs text-slate-500">
              You answered {scoreCount} out of {totalCount} questions correctly.
            </p>
          </div>

          {/* Question Breakdown List */}
          <div className="space-y-4 max-w-2xl mx-auto pt-4 border-t border-slate-100">
            <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider">
              Question Summary
            </h3>
            {quizData.questions.map((q, idx) => {
              const answerRec = userAnswers.find((a) => a.questionIdx === idx);
              return (
                <div
                  key={idx}
                  className="p-4 rounded-2xl border border-slate-200/90 bg-slate-50/50 space-y-2 text-xs"
                >
                  <div className="flex items-start justify-between gap-3">
                    <span className="font-semibold text-slate-900">
                      {idx + 1}. {q.question}
                    </span>
                    {answerRec?.isCorrect ? (
                      <span className="inline-flex items-center space-x-1 text-emerald-600 font-semibold flex-shrink-0">
                        <CheckCircle2 className="w-4 h-4" />
                        <span>Correct</span>
                      </span>
                    ) : (
                      <span className="inline-flex items-center space-x-1 text-rose-600 font-semibold flex-shrink-0">
                        <XCircle className="w-4 h-4" />
                        <span>Incorrect</span>
                      </span>
                    )}
                  </div>

                  <div className="text-slate-600 space-y-0.5 pt-1">
                    <div>
                      <span className="font-medium text-slate-400">Your Answer: </span>
                      <span className={answerRec?.isCorrect ? 'text-emerald-700 font-medium' : 'text-rose-700 font-medium'}>
                        {answerRec?.selected || 'None'}
                      </span>
                    </div>
                    {!answerRec?.isCorrect && (
                      <div>
                        <span className="font-medium text-slate-400">Correct Answer: </span>
                        <span className="text-emerald-700 font-semibold">{q.correct_answer}</span>
                      </div>
                    )}
                  </div>

                  <div className="text-[11px] font-mono text-slate-400 pt-1">
                    Source: {q.source_document} &bull; Page {q.page_number}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="text-center pt-2">
            <button
              onClick={() => {
                setQuizData(null);
                setQuizFinished(false);
              }}
              className="inline-flex items-center space-x-2 px-6 py-2.5 bg-brand-600 hover:bg-brand-700 text-white text-xs sm:text-sm font-semibold rounded-xl shadow-sm transition-all"
            >
              <RotateCcw className="w-4 h-4" />
              <span>Configure Another Quiz</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
};

import { useEffect, useState } from 'react';
import { api } from '../api/client';
import type { QuizDetail, QuizListResponse, QuizSubmitResult } from '../api/types';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { Loading } from '../components/Loading';

const LETTERS = ['A', 'B', 'C', 'D'];

function message(reason: unknown, fallback: string): string {
  return reason instanceof Error ? reason.message : fallback;
}

export default function Quiz() {
  const [list, setList] = useState<QuizListResponse | null>(null);
  const [active, setActive] = useState<QuizDetail | null>(null);
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [result, setResult] = useState<QuizSubmitResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .getQuizzes()
      .then((response) => {
        if (!cancelled) setList(response);
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(message(reason, 'Testlar yuklanmadi.'));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function openQuiz(quizId: number) {
    setBusy(true);
    setError(null);
    try {
      const detail = await api.getQuiz(quizId);
      setActive(detail);
      setAnswers({});
      setResult(null);
    } catch (reason: unknown) {
      setError(message(reason, 'Test ochilmadi.'));
    } finally {
      setBusy(false);
    }
  }

  async function choose(index: number, option: number) {
    if (!active || busy) return;
    const next = { ...answers, [index]: option };
    setAnswers(next);
    if (Object.keys(next).length >= active.questions.length) {
      setBusy(true);
      setError(null);
      try {
        const payload = Object.fromEntries(
          Object.entries(next).map(([key, value]) => [key, value]),
        );
        setResult(await api.submitQuiz(active.id, payload));
      } catch (reason: unknown) {
        setError(message(reason, 'Natija yuborilmadi.'));
      } finally {
        setBusy(false);
      }
    }
  }

  function backToList() {
    setActive(null);
    setResult(null);
    setAnswers({});
    setError(null);
  }

  if (loading) return <Loading label="AI testlar yuklanmoqda..." />;

  if (result) {
    const percent = result.total ? Math.round((result.score * 100) / result.total) : 0;
    return (
      <div className="space-y-4">
        <Card title="🏁 Test natijasi" subtitle="Har bir javobning izohi quyida">
          <div className="rounded-xl bg-accent/10 p-4 text-center">
            <p className="text-3xl font-bold text-accent">
              {result.score}/{result.total}
            </p>
            <p className="mt-1 text-xs text-slate-400">{percent}% to'g'ri javob</p>
          </div>
          <div className="mt-4 space-y-3">
            {result.details.map((item, index) => (
              <div key={index} className="rounded-xl bg-slate-800/60 p-3">
                <p className="text-sm font-medium text-white">
                  {item.is_correct ? '✅' : '❌'} {item.question}
                </p>
                <p className="mt-1 text-xs text-slate-400">
                  Siz: {item.selected === null ? '—' : LETTERS[item.selected]} · To'g'ri:{' '}
                  {LETTERS[item.correct] ?? '—'}
                </p>
                {item.explanation && (
                  <p className="mt-1 text-xs leading-relaxed text-slate-500">{item.explanation}</p>
                )}
              </div>
            ))}
          </div>
        </Card>
        <button
          type="button"
          onClick={backToList}
          className="w-full rounded-xl bg-accent px-4 py-3 text-sm font-semibold text-white"
        >
          Boshqa testlar
        </button>
      </div>
    );
  }

  if (active) {
    const index = Object.keys(answers).length;
    const question = active.questions[index];
    if (!question) return null;
    return (
      <div className="space-y-4">
        <Card title={active.subject} subtitle={`Savol ${index + 1}/${active.questions.length}`}>
          <p className="mb-4 text-sm leading-relaxed text-white">{question.question}</p>
          <div className="space-y-2">
            {question.options.map((option, optionIndex) => (
              <button
                key={optionIndex}
                type="button"
                disabled={busy}
                onClick={() => choose(index, optionIndex)}
                className="flex w-full items-center gap-3 rounded-xl border border-slate-600/70 bg-slate-800/60 px-3 py-3 text-left text-sm text-slate-200 transition-colors hover:bg-slate-700/60 disabled:opacity-60"
              >
                <span className="font-bold text-accent">{LETTERS[optionIndex]}</span>
                <span>{option}</span>
              </button>
            ))}
          </div>
          {error && <p className="mt-3 text-xs text-rose-400">{error}</p>}
        </Card>
        <button
          type="button"
          onClick={backToList}
          className="w-full rounded-xl border border-slate-600 px-4 py-3 text-sm font-medium text-slate-300"
        >
          ◀️ Testlar ro'yxati
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <Card title="📝 AI testlarim" subtitle="Gemini tayyorlagan sinf testlari">
        {list && list.items.length > 0 ? (
          <div className="space-y-3">
            {list.items.map((item) => (
              <button
                key={item.id}
                type="button"
                disabled={busy || item.status !== 'ready'}
                onClick={() => openQuiz(item.id)}
                className="flex w-full items-center justify-between gap-3 rounded-xl bg-slate-800/60 px-3 py-3 text-left transition-colors hover:bg-slate-700/60 disabled:opacity-60"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-white">{item.subject}</p>
                  <p className="text-xs text-slate-500">
                    {item.status === 'ready' ? `${item.questions} savol` : '⏳ tayyorlanadi'}
                  </p>
                </div>
                <span className="shrink-0 rounded-lg bg-accent/15 px-3 py-1.5 text-xs font-semibold text-accent">
                  {item.score === null ? '▶️' : `${item.score}/${item.total ?? 0}`}
                </span>
              </button>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="🧠"
            title="Hozircha test yo'q"
            message="Admin panelidan «🤖 AI test yaratish» orqali sinfingiz uchun test tayyorlang."
          />
        )}
        {error && <p className="mt-3 text-xs text-rose-400">{error}</p>}
      </Card>
    </div>
  );
}

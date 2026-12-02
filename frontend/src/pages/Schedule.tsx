import { useEffect, useState } from 'react';
import { api, type ScheduleKind } from '../api/client';
import type { DaySchedule, Lesson, WeekSchedule } from '../api/types';
import { EmptyState } from '../components/EmptyState';
import { Loading } from '../components/Loading';

type CachedSchedule = DaySchedule | WeekSchedule;

const TABS: Array<{ id: ScheduleKind; label: string }> = [
  { id: 'today', label: 'Bugungi' },
  { id: 'tomorrow', label: 'Ertangi' },
  { id: 'week', label: 'Haftalik' },
];

const DAY_NAMES = ['Dushanba', 'Seshanba', 'Chorshanba', 'Payshanba', 'Juma', 'Shanba'];

function formatDate(value: string): string {
  const parts = value.slice(0, 10).split('-');
  return parts.length === 3 ? `${parts[2]}.${parts[1]}.${parts[0]}` : value;
}

function LessonCard({ lesson }: { lesson: Lesson }) {
  return (
    <div className="rounded-xl bg-card p-4 shadow-lg shadow-black/10">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-accent/15 text-sm font-bold text-accent">
            {lesson.period}
          </span>
          <div className="min-w-0">
            <p className="truncate font-semibold text-white">{lesson.subject}</p>
            <p className="text-xs tabular-nums text-accent">
              {lesson.start_time} – {lesson.end_time}
            </p>
          </div>
        </div>
        <span className="shrink-0 rounded-md bg-slate-700/70 px-2 py-1 text-[10px] text-slate-400">
          {lesson.period}-dars
        </span>
      </div>
      {(lesson.teacher || lesson.room) && (
        <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 border-t border-white/5 pt-3 text-xs text-slate-400">
          {lesson.teacher && <span>👤 {lesson.teacher}</span>}
          {lesson.room && <span>🚪 {lesson.room}</span>}
        </div>
      )}
      {(lesson.topic || lesson.homework) && (
        <div className="mt-2 space-y-1 text-xs text-slate-400">
          {lesson.topic && <p>📝 {lesson.topic}</p>}
          {lesson.homework && <p>📚 {lesson.homework}</p>}
        </div>
      )}
    </div>
  );
}

export default function Schedule() {
  const [kind, setKind] = useState<ScheduleKind>('today');
  const [cache, setCache] = useState<Partial<Record<ScheduleKind, CachedSchedule>>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (cache[kind]) return;
    let cancelled = false;
    setLoading(true);
    setError(null);

    const request = kind === 'week' ? api.getSchedule('week') : api.getSchedule(kind);
    void request
      .then((result) => {
        if (cancelled) return;
        setCache((previous) => ({ ...previous, [kind]: result }));
      })
      .catch((reason: unknown) => {
        if (cancelled) return;
        setError(reason instanceof Error ? reason.message : 'Jadval yuklanmadi.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [kind, cache]);

  const cached = cache[kind];

  return (
    <div className="space-y-4">
      <div className="flex rounded-xl bg-card p-1" role="tablist" aria-label="Jadval turi">
        {TABS.map((tab) => {
          const active = tab.id === kind;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setKind(tab.id)}
              className={`flex-1 rounded-lg px-2 py-2 text-sm font-medium transition-all duration-200 ${
                active ? 'bg-accent text-white shadow-md shadow-accent/25' : 'text-slate-400 hover:text-white'
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {loading && !cached ? (
        <Loading label="Jadval yuklanmoqda..." />
      ) : error && !cached ? (
        <EmptyState icon="⚠️" title="Jadval yuklanmadi" message={error} />
      ) : kind === 'week' ? (
        cached && 'days' in cached ? (
          <WeekView week={cached} />
        ) : (
          <EmptyState icon="📅" title="Haftalik jadval topilmadi" />
        )
      ) : cached && 'lessons' in cached ? (
        <DayView day={cached} />
      ) : (
        <EmptyState icon="📅" title="Jadval topilmadi" />
      )}
    </div>
  );
}

function DayView({ day }: { day: DaySchedule }) {
  return (
    <div className="space-y-3">
      <div className="flex items-baseline justify-between px-1">
        <h1 className="text-lg font-semibold text-white">{day.day_name || 'Bugun'}</h1>
        <span className="text-xs text-slate-400">
          {formatDate(day.date)} · {day.class_name}
        </span>
      </div>
      {day.lessons.length > 0 ? (
        <div className="space-y-2">
          {day.lessons.map((lesson) => (
            <LessonCard key={`${lesson.period}-${lesson.subject}`} lesson={lesson} />
          ))}
        </div>
      ) : (
        <EmptyState icon="🗓️" title="Dars yo'q" message="Bu kunga darslar kiritilmagan." />
      )}
    </div>
  );
}

function WeekView({ week }: { week: WeekSchedule }) {
  const periodCount = Math.max(
    0,
    ...week.days.map((day) => Math.max(0, ...day.lessons.map((lesson) => lesson.period))),
  );
  const periods = Array.from({ length: periodCount }, (_, index) => index + 1);

  if (periods.length === 0) {
    return <EmptyState icon="🗓️" title="Haftalik jadval bo'sh" message="Darslar hali kiritilmagan." />;
  }

  return (
    <div className="space-y-3">
      <div className="flex items-baseline justify-between px-1">
        <h1 className="text-lg font-semibold text-white">Haftalik jadval</h1>
        <span className="text-xs text-slate-400">{week.class_name}</span>
      </div>
      <div className="overflow-x-auto rounded-xl bg-card shadow-lg shadow-black/10">
        <table className="w-full min-w-[560px] border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-white/10">
              <th className="sticky left-0 z-10 bg-card p-2.5 font-semibold text-slate-400">№</th>
              {week.days.map((day, index) => (
                <th key={day.date} className="min-w-[88px] p-2.5 font-semibold text-white">
                  {DAY_NAMES[index]?.slice(0, 2) ?? day.day_name.slice(0, 2)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {periods.map((period) => (
              <tr key={period} className="border-b border-white/5 last:border-0">
                <th className="sticky left-0 z-10 bg-card p-2.5 font-bold text-accent">{period}</th>
                {week.days.map((day) => {
                  const lesson = day.lessons.find((item) => item.period === period);
                  return (
                    <td key={`${day.date}-${period}`} className="p-2 align-top">
                      {lesson ? (
                        <div className="space-y-1">
                          <p className="font-semibold leading-tight text-white">{lesson.subject}</p>
                          {lesson.teacher && (
                            <p className="truncate leading-tight text-accent">{lesson.teacher}</p>
                          )}
                          <p className="tabular-nums text-slate-500">{lesson.start_time}</p>
                          {lesson.room && <p className="text-slate-500">{lesson.room}</p>}
                        </div>
                      ) : (
                        <span className="text-slate-700">—</span>
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="px-1 text-[11px] text-slate-500">To'liq ko'rish uchun jadvalni suring →</p>
    </div>
  );
}

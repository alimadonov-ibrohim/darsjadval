import { useEffect, useState } from 'react';
import { api } from '../api/client';
import type { HomeworkResponse } from '../api/types';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { Loading } from '../components/Loading';

function field(item: Record<string, unknown>, keys: string[]): string {
  for (const key of keys) {
    const value = item[key];
    if (value !== undefined && value !== null && value !== '') return String(value);
  }
  return '—';
}

export default function Homework() {
  const [data, setData] = useState<HomeworkResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .getHomework()
      .then((response) => {
        if (!cancelled) setData(response);
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(reason instanceof Error ? reason.message : 'Vazifalar yuklanmadi.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) return <Loading label="Vazifalar yuklanmoqda..." />;

  const hasHomework = Boolean(data?.connected && data.items.length > 0);

  return (
    <div className="space-y-4">
      <Card title="Uy vazifalari" subtitle="Rasmiy eMaktab ma'lumotlari">
        {hasHomework ? (
          <div className="space-y-3">
            {data?.items.map((item, index) => (
              <article key={item.id ?? index} className="rounded-xl bg-slate-800/60 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-white">
                      {field(item, ['title', 'task', 'subject', 'description'])}
                    </p>
                    <p className="mt-1 text-xs text-slate-400">{field(item, ['subject', 'lesson'])}</p>
                  </div>
                  <span className="shrink-0 rounded-md bg-slate-700 px-2 py-1 text-[11px] text-slate-300">
                    {field(item, ['status', 'due_date', 'deadline'])}
                  </span>
                </div>
                {item.homework && (
                  <p className="mt-3 whitespace-pre-wrap border-t border-white/5 pt-3 text-xs leading-relaxed text-slate-400">
                    {String(item.homework)}
                  </p>
                )}
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="📚"
            title={error ? 'Vazifalar yuklanmadi' : 'eMaktab hisobi ulanmagan'}
            message={error ?? data?.message ?? 'Rasmiy eMaktab API ulanishi hozircha mavjud emas.'}
          />
        )}
      </Card>
    </div>
  );
}

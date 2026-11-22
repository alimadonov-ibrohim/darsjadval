import { useEffect, useState } from 'react';
import { api } from '../api/client';
import type { GradesResponse } from '../api/types';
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

export default function Grades() {
  const [data, setData] = useState<GradesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    api
      .getGrades()
      .then((response) => {
        if (!cancelled) setData(response);
      })
      .catch((reason: unknown) => {
        if (!cancelled) setError(reason instanceof Error ? reason.message : 'Baholar yuklanmadi.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (loading) return <Loading label="Baholar yuklanmoqda..." />;

  const hasGrades = Boolean(data?.connected && data.items.length > 0);

  return (
    <div className="space-y-4">
      <Card title="Baholarim" subtitle="Rasmiy eMaktab ma'lumotlari">
        {hasGrades ? (
          <div className="space-y-3">
            {data &&
              data.average !== null && (
                <div className="rounded-xl bg-accent/10 p-4 text-center">
                  <p className="text-3xl font-bold text-accent">{data.average}</p>
                  <p className="mt-1 text-xs text-slate-400">O'rtacha o'zlashtirish</p>
                </div>
              )}
            {data?.items.map((item, index) => (
              <div
                key={item.id ?? index}
                className="flex items-center justify-between gap-3 rounded-xl bg-slate-800/60 p-3"
              >
                <div className="min-w-0">
                  <p className="truncate text-sm font-medium text-white">
                    {field(item, ['subject', 'lesson', 'fan'])}
                  </p>
                  <p className="text-xs text-slate-500">{field(item, ['date', 'created_at'])}</p>
                </div>
                <span className="shrink-0 rounded-lg bg-accent/15 px-3 py-1.5 text-sm font-semibold text-accent">
                  {field(item, ['grade', 'value', 'mark', 'ball'])}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="📊"
            title={error ? 'Baholar yuklanmadi' : 'eMaktab hisobi ulanmagan'}
            message={error ?? data?.message ?? 'Rasmiy eMaktab API ulanishi hozircha mavjud emas.'}
          />
        )}
      </Card>
    </div>
  );
}

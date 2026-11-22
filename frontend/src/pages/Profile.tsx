import { useState } from 'react';
import { ApiError, api } from '../api/client';
import type { User } from '../api/types';
import { Card } from '../components/Card';

const CLASS_NAMES = Array.from({ length: 7 }, (_, index) => 5 + index).flatMap((grade) =>
  ['A', 'B', 'C'].map((letter) => `${grade}-${letter}`),
);

interface ProfileProps {
  user: User;
}

function formatDate(value: string | null): string {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value.slice(0, 10) : date.toLocaleDateString('uz-UZ');
}

export default function Profile({ user }: ProfileProps) {
  const [selectedClass, setSelectedClass] = useState(
    user.class_name && CLASS_NAMES.includes(user.class_name) ? user.class_name : (CLASS_NAMES[0] ?? '5-A'),
  );
  const [sending, setSending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [isError, setIsError] = useState(false);

  const fullName = `${user.first_name} ${user.last_name}`.trim() || "O'quvchi";

  async function submitClassChange(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSending(true);
    setMessage(null);
    setIsError(false);
    try {
      await api.requestClassChange(selectedClass);
      setMessage("So'rov admin tasdiqiga yuborildi");
    } catch (reason: unknown) {
      setIsError(true);
      setMessage(
        reason instanceof ApiError ? reason.message : 'So\'rov yuborilmadi, keyinroq urinib ko\'ring.',
      );
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="space-y-4">
      <Card title="Shaxsiy ma'lumotlar">
        <div className="flex items-center gap-4">
          <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-accent/20 text-xl font-bold text-accent">
            {fullName.charAt(0).toUpperCase()}
          </div>
          <div className="min-w-0">
            <p className="truncate text-lg font-semibold text-white">{fullName}</p>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              {user.class_name ? (
                <span className="rounded-full bg-accent/15 px-2 py-0.5 text-xs font-semibold text-accent">
                  {user.class_name}-sinf
                </span>
              ) : (
                <span className="rounded-full bg-slate-700 px-2 py-0.5 text-xs text-slate-300">
                  Sinf tanlanmagan
                </span>
              )}
              {user.is_admin && (
                <span className="rounded-full bg-amber-500/15 px-2 py-0.5 text-xs text-amber-400">Admin</span>
              )}
            </div>
          </div>
        </div>
        <dl className="mt-4 space-y-2 border-t border-white/5 pt-4 text-sm">
          <div className="flex items-center justify-between gap-3">
            <dt className="text-slate-400">Telegram ID</dt>
            <dd className="font-medium tabular-nums text-slate-200">{user.telegram_id}</dd>
          </div>
          {user.username && (
            <div className="flex items-center justify-between gap-3">
              <dt className="text-slate-400">Username</dt>
              <dd className="truncate font-medium text-slate-200">@{user.username}</dd>
            </div>
          )}
          <div className="flex items-center justify-between gap-3">
            <dt className="text-slate-400">Ro'yxatdan o'tgan sana</dt>
            <dd className="font-medium text-slate-200">{formatDate(user.created_at)}</dd>
          </div>
        </dl>
      </Card>

      <Card title="eMaktab ulanishi" subtitle="Baholar, vazifalar va davomat">
        <p className="text-sm leading-relaxed text-slate-400">
          Rasmiy eMaktab API hujjatlari tasdiqlanmaguncha hisob ulash mumkin emas. Hozircha hech qanday
          ma'lumot ko'rsatilmaydi.
        </p>
        <button
          type="button"
          disabled
          className="mt-4 w-full cursor-not-allowed rounded-xl bg-slate-700/50 px-4 py-3 text-sm font-medium text-slate-500"
        >
          Rasmiy API hujjatlari tasdiqlanmaguncha ulash mumkin emas
        </button>
      </Card>

      <Card title="Sinfni o'zgartirish" subtitle="So'rov admin tomonidan ko'rib chiqiladi">
        <form onSubmit={(event) => void submitClassChange(event)} className="space-y-3">
          <label htmlFor="class-select" className="block text-xs text-slate-400">
            Yangi sinf
          </label>
          <select
            id="class-select"
            value={selectedClass}
            onChange={(event) => setSelectedClass(event.target.value)}
            className="w-full rounded-xl border border-slate-600 bg-slate-800 px-3 py-3 text-sm text-white outline-none transition-colors focus:border-accent"
          >
            {CLASS_NAMES.map((name) => (
              <option key={name} value={name}>
                {name}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={sending}
            className="w-full rounded-xl bg-accent px-4 py-3 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {sending ? 'Yuborilmoqda...' : 'So‘rov yuborish'}
          </button>
          {message && (
            <p
              role="status"
              className={`rounded-xl px-3 py-2 text-sm ${
                isError ? 'bg-red-500/10 text-red-300' : 'bg-emerald-500/10 text-emerald-300'
              }`}
            >
              {message}
            </p>
          )}
        </form>
      </Card>
    </div>
  );
}

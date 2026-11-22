import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { DaySchedule } from '../api/types';
import { EmptyState } from './EmptyState';

const FALLBACK_LABELS = ['Du', 'Se', 'Ch', 'Pa', 'Ju', 'Sh'];

function shortLabel(day: DaySchedule, index: number): string {
  const name = day.day_name?.trim();
  if (!name) return FALLBACK_LABELS[index] ?? '?';
  const match = /^(dushanba|seshanba|chorshanba|payshanba|juma|shanba)/i.exec(name);
  if (match) return match[1].slice(0, 3).charAt(0).toUpperCase() + match[1].slice(1, 3);
  return name.length > 3 ? name.slice(0, 3) : name;
}

export function WeekChart({ days }: { days: DaySchedule[] }) {
  const data = days.map((day, index) => ({
    label: shortLabel(day, index),
    lessons: day.lessons.length,
  }));

  if (data.length === 0 || data.every((item) => item.lessons === 0)) {
    return <EmptyState icon="📊" title="Haftalik darslar topilmadi" compact />;
  }

  return (
    <div className="h-48 w-full" aria-label="Haftalik darslar soni">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 4, right: 4, left: -24, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#374151" vertical={false} />
          <XAxis dataKey="label" tick={{ fill: '#9CA3AF', fontSize: 11 }} axisLine={false} tickLine={false} />
          <YAxis
            allowDecimals={false}
            tick={{ fill: '#9CA3AF', fontSize: 11 }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            cursor={{ fill: 'rgba(59, 130, 246, 0.08)' }}
            contentStyle={{
              backgroundColor: '#111827',
              border: '1px solid #374151',
              borderRadius: 12,
              color: '#F9FAFB',
              fontSize: 12,
            }}
            labelStyle={{ color: '#F9FAFB' }}
          />
          <Bar dataKey="lessons" name="Darslar" fill="#3B82F6" radius={[6, 6, 0, 0]} maxBarSize={36} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

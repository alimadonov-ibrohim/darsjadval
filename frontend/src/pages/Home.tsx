import { useEffect, useState } from 'react';
import { api } from '../api/client';
import type {
  Announcement,
  DaySchedule,
  GradesResponse,
  HomeworkResponse,
  Lesson,
  NextLesson,
  WeekSchedule,
} from '../api/types';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { Loading } from '../components/Loading';
import { WeekChart } from '../components/WeekChart';

interface HomeData {
  today: DaySchedule | null;
  next: NextLesson | null;
  week: WeekSchedule | null;
  announcements: Announcement[] | null;
  grades: GradesResponse | null;
  homework: HomeworkResponse | null;
}

const EMPTY_DATA: HomeData = {
  today: null,
  next: null,
  week: null,
  announcements: null,
  grades: null,
  homework: null,
};

function formatDate(value: string | null | undefined): string {
  if (!value) return '';
  const parts = value.slice(0, 10).split('-');
  return parts.length === 3 ? `${parts[2]}.${parts[1]}.${parts[0]}` : value;
}

function formatCountdown(total: number): string {
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const seconds = total % 60;
  return [hours, minutes, seconds].map((part) => String(part).padStart(2, '0')).join(':');
}

function LessonRow({ lesson }: { lesson: Lesson }) {
  return (
    <div className="flex items-start gap-3 rounded-xl bg-slate-800/60 p-3">
      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/15 text-xs font-bold text-accent">
        {lesson.period}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-baseline justify-between gap-2">
          <p className="truncate text-sm font-semibold text-white">{lesson.subject}</p>
          <span className="shrink-0 text-xs tabular-nums text-slate-400">
            {lesson.start_time}–{lesson.end_time}
          </span>
        </div>
        {(lesson.teacher || lesson.room) && (
          <p className="mt-1 truncate text-xs text-slate-400">
            {[lesson.teacher && `👤 ${lesson.teacher}`, lesson.room && `🚪 ${lesson.room}`]
              .filter(Boolean)
              .join(' · ')}
          </p>
        )}
      </div>
    </div>
  );
}

export default function Home() {
  const [data, setData] = useState<HomeData>(EMPTY_DATA);
  const [loading, setLoading] = useState(true);
  const [remaining, setRemaining] = useState<number | null>(null);

  useEffect(() => {
    let cancelled = false;

    void Promise.allSettled([
      api.getSchedule('today'),
      api.getNext(),
      api.getSchedule('week'),
      api.getAnnouncements(),
      api.getGrades(),
      api.getHomework(),
    ]).then(([today, next, week, announcements, grades, homework]) => {
      if (cancelled) return;
      setData({
        today: today.status === 'fulfilled' ? today.value : null,
        next: next.status === 'fulfilled' ? next.value : null,
        week: week.status === 'fulfilled' ? week.value : null,
        announcements: announcements.status === 'fulfilled' ? announcements.value : null,
        grades: grades.status === 'fulfilled' ? grades.value : null,
        homework: homework.status === 'fulfilled' ? homework.value : null,
      });
      setLoading(false);
    });

    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!data.next) {
      setRemaining(null);
      return;
    }
    const target = Date.now() + data.next.seconds_until * 1000;
    const tick = () => setRemaining(Math.max(0, Math.floor((target - Date.now()) / 1000)));
    tick();
    const interval = window.setInterval(tick, 1000);
    return () => window.clearInterval(interval);
  }, [data.next]);

  if (loading) return <Loading label="Ma'lumotlar yuklanmoqda..." />;

  const nextLesson = data.next;
  const grades = data.grades;
  const homework = data.homework;

  return (
    <div className="space-y-4">
      <Card
        title="Keyingi dars"
        subtitle={nextLesson ? `${formatDate(nextLesson.date)} · ${nextLesson.class_name}` : undefined}
      >
        {nextLesson ? (
          <div>
            <div className="rounded-xl bg-gradient-to-br from-accent/25 to-accent/5 p-4 text-center">
              <p className="text-xs uppercase tracking-widest text-accent">Boshlanishiga</p>
              <p className="mt-1 text-4xl font-bold tabular-nums text-white">
                {remaining === null ? '—' : formatCountdown(remaining)}
              </p>
              <p className="mt-1 text-xs text-slate-400">soat : daqiqa : soniya</p>
            </div>
            <div className="mt-3 flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="truncate text-base font-semibold text-white">{nextLesson.lesson.subject}</p>
                <p className="mt-0.5 text-xs text-slate-400">
                  {nextLesson.lesson.start_time}–{nextLesson.lesson.end_time}
                  {nextLesson.lesson.room ? ` · ${nextLesson.lesson.room}` : ''}
                </p>
              </div>
              <span className="shrink-0 rounded-lg bg-slate-700 px-2 py-1 text-xs text-slate-300">
                {nextLesson.lesson.period}-dars
              </span>
            </div>
          </div>
        ) : (
          <EmptyState icon="⏰" title="Keyingi dars topilmadi" message="Jadvalda yaqinlashib kelayotgan dars yo'q." compact />
        )}
      </Card>

      <Card
        title="Bugungi darslar"
        subtitle={data.today ? `${data.today.day_name} · ${formatDate(data.today.date)}` : undefined}
      >
        {data.today && data.today.lessons.length > 0 ? (
          <div className="space-y-2">
            {data.today.lessons.map((lesson) => (
              <LessonRow key={`${lesson.period}-${lesson.subject}`} lesson={lesson} />
            ))}
          </div>
        ) : (
          <EmptyState
            icon="📅"
            title={data.today ? "Bugun dars yo'q" : 'Bugungi jadval yuklanmadi'}
            message={data.today ? 'Bu kunga darslar kiritilmagan.' : 'Keyinroq qayta urinib ko‘ring.'}
            compact
          />
        )}
      </Card>

      <Card title="Haftalik darslar" subtitle="Har kundagi darslar soni">
        {data.week ? (
          <WeekChart days={data.week.days} />
        ) : (
          <EmptyState icon="📊" title="Haftalik jadval yuklanmadi" compact />
        )}
      </Card>

      <Card title="Oxirgi baholar" subtitle="O'rtacha o'zlashtirish">
        {grades && grades.items.length > 0 ? (
          <div className="space-y-3">
            {grades.average !== null && (
              <div className="rounded-xl bg-accent/10 p-3 text-center">
                <p className="text-2xl font-bold text-accent">{grades.average}</p>
                <p className="text-xs text-slate-400">O'rtacha baho</p>
              </div>
            )}
            {grades.items.slice(0, 3).map((item, index) => (
              <div key={item.id ?? index} className="flex items-center justify-between rounded-xl bg-slate-800/60 p-3">
                <span className="text-sm text-white">{item.subject ?? item.lesson ?? 'Fan'}</span>
                <span className="text-sm font-semibold text-accent">
                  {String(item.grade ?? item.value ?? item.mark ?? '—')}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="📊"
            title="eMaktab hisobi ulanmagan"
            message={grades?.message ?? "Baholar yuklanmadi."}
            compact
          />
        )}
      </Card>

      <Card title="Uy vazifalari">
        {homework && homework.items.length > 0 ? (
          <div className="space-y-2">
            {homework.items.slice(0, 3).map((item, index) => (
              <div key={item.id ?? index} className="rounded-xl bg-slate-800/60 p-3">
                <p className="text-sm font-medium text-white">{item.title ?? item.subject ?? 'Vazifa'}</p>
                <p className="mt-1 text-xs text-slate-400">
                  {item.due_date ?? item.deadline ?? item.status ?? ''}
                </p>
              </div>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="📚"
            title="Vazifalar mavjud emas"
            message={homework?.message ?? 'Uy vazifalari yuklanmadi.'}
            compact
          />
        )}
      </Card>

      <Card title="Yangi e'lonlar">
        {data.announcements && data.announcements.length > 0 ? (
          <div className="space-y-2">
            {data.announcements.slice(0, 5).map((announcement) => (
              <article key={announcement.id} className="rounded-xl bg-slate-800/60 p-3">
                <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-200">{announcement.text}</p>
                <div className="mt-2 flex items-center justify-between gap-2 text-[11px] text-slate-500">
                  <span className="truncate">
                    {announcement.author_name} · {formatDate(announcement.created_at)}
                  </span>
                  <span>
                    {announcement.has_photo ? '🖼️ ' : ''}
                    {announcement.has_document ? '📎' : ''}
                  </span>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <EmptyState
            icon="📢"
            title={data.announcements ? "Yangi e'lonlar yo'q" : "E'lonlar yuklanmadi"}
            compact
          />
        )}
      </Card>
    </div>
  );
}

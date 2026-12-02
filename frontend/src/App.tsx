import { useState } from 'react';
import { BottomNav, type Tab } from './components/BottomNav';
import { Loading } from './components/Loading';
import { useAuth } from './hooks/useAuth';
import { useTelegram } from './hooks/useTelegram';
import Grades from './pages/Grades';
import Home from './pages/Home';
import Homework from './pages/Homework';
import Profile from './pages/Profile';
import Schedule from './pages/Schedule';
import Quiz from './pages/Quiz';

const PAGE_TITLES: Record<Tab, string> = {
  home: 'Bosh sahifa',
  schedule: 'Dars jadvali',
  grades: 'Baholar',
  homework: 'Uy vazifalari',
  tests: 'AI testlar',
  profile: 'Profil',
};

export default function App() {
  const auth = useAuth();
  const { user: telegramUser } = useTelegram();
  const [activeTab, setActiveTab] = useState<Tab>('home');

  if (auth.status === 'loading') return <Loading label="Darsjadvarga xush kelibsiz..." />;

  if (auth.status === 'error' || !auth.user) {
    const registrationRequired = auth.isRegistrationRequired;
    const telegramRequired = auth.isTelegramRequired;
    const showBotLink = (registrationRequired || telegramRequired) && auth.botUrl;
    return (
      <div className="flex min-h-screen items-center justify-center bg-base px-6">
        <div className="w-full max-w-sm rounded-2xl bg-card p-6 text-center shadow-xl">
          <span className="text-4xl" aria-hidden="true">
            {registrationRequired ? '🤖' : telegramRequired ? '📱' : '⚠️'}
          </span>
          <h1 className="mt-4 text-lg font-semibold text-white">
            {registrationRequired
              ? "Botda ro'yxatdan o'ting"
              : telegramRequired
                ? 'Telegram ichida oching'
                : 'Kirishda xatolik'}
          </h1>
          <p className="mt-2 text-sm leading-relaxed text-slate-400">
            {registrationRequired
              ? auth.registrationMessage
              : telegramRequired
                ? 'Bu mini app faqat Telegram ichida ishlaydi. Quyidagi tugma orqali botni ochib, “Dars jadvali”ni tanlang.'
                : (auth.error?.message ?? 'Noma\'lum xatolik.')}
          </p>
          {showBotLink && auth.botUrl && (
            <a
              href={auth.botUrl}
              target="_blank"
              rel="noreferrer"
              className="mt-5 block w-full rounded-xl bg-accent px-4 py-3 text-sm font-semibold text-white transition-colors duration-200 hover:bg-blue-500"
            >
              {telegramRequired ? 'Bot orqali ochish' : "Botga o'tish"}
            </a>
          )}
          <button
            type="button"
            onClick={auth.retry}
            className="mt-3 w-full rounded-xl border border-slate-600 px-4 py-3 text-sm font-medium text-slate-300 transition-colors duration-200 hover:bg-slate-700/50"
          >
            Qayta urinish
          </button>
        </div>
      </div>
    );
  }

  const user = auth.user;
  const displayName = [user.first_name, user.last_name].filter(Boolean).join(' ') || telegramUser?.first_name || 'O‘quvchi';

  return (
    <div className="min-h-screen bg-base text-slate-100">
      <header className="sticky top-0 z-40 border-b border-white/5 bg-base/95 px-4 pb-3 pt-[calc(env(safe-area-inset-top)+14px)] backdrop-blur-lg">
        <div className="mx-auto flex max-w-lg items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-accent text-lg font-extrabold text-white shadow-lg shadow-accent/30">
              D
            </div>
            <div className="min-w-0">
              <p className="text-sm font-extrabold tracking-[0.18em] text-white">DARSJADVAL</p>
              <p className="truncate text-[11px] text-slate-400">{PAGE_TITLES[activeTab]}</p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {user.class_name && (
              <span className="rounded-full bg-accent/15 px-2 py-1 text-xs font-semibold text-accent">
                {user.class_name}
              </span>
            )}
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-slate-700 text-xs font-bold text-white">
              {displayName.charAt(0).toUpperCase()}
            </span>
          </div>
        </div>
        <div className="mx-auto mt-3 max-w-lg">
          <p className="text-[11px] text-slate-400">Assalomu alaykum,</p>
          <p className="truncate text-base font-semibold text-white">{displayName}</p>
        </div>
      </header>

      <main key={activeTab} className="fade-in mx-auto max-w-lg space-y-4 px-4 pb-28 pt-4">
        {activeTab === 'home' && <Home />}
        {activeTab === 'schedule' && <Schedule />}
        {activeTab === 'grades' && <Grades />}
        {activeTab === 'homework' && <Homework />}
        {activeTab === 'tests' && <Quiz />}
        {activeTab === 'profile' && <Profile user={user} />}
      </main>

      <BottomNav active={activeTab} onChange={setActiveTab} />
    </div>
  );
}

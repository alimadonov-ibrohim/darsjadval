export type Tab = 'home' | 'schedule' | 'grades' | 'homework' | 'tests' | 'profile';

interface BottomNavProps {
  active: Tab;
  onChange: (tab: Tab) => void;
}

const ITEMS: Array<{ id: Tab; icon: string; label: string }> = [
  { id: 'home', icon: '🏠', label: 'Bosh sahifa' },
  { id: 'schedule', icon: '📅', label: 'Jadval' },
  { id: 'grades', icon: '📊', label: 'Baholar' },
  { id: 'homework', icon: '📚', label: 'Vazifalar' },
  { id: 'tests', icon: '🧠', label: 'Testlar' },
  { id: 'profile', icon: '👤', label: 'Profil' },
];

export function BottomNav({ active, onChange }: BottomNavProps) {
  return (
    <nav
      className="fixed inset-x-0 bottom-0 z-50 border-t border-white/10 bg-card/95 pb-[calc(env(safe-area-inset-bottom)+6px)] backdrop-blur-lg"
      aria-label="Asosiy navigatsiya"
    >
      <div className="mx-auto flex max-w-lg items-stretch justify-around px-1 pt-2">
        {ITEMS.map((item) => {
          const isActive = item.id === active;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onChange(item.id)}
              aria-label={item.label}
              aria-current={isActive ? 'page' : undefined}
              className={`flex min-w-0 flex-1 flex-col items-center gap-1 rounded-xl py-1.5 text-[10px] font-medium transition-all duration-200 active:scale-95 ${
                isActive ? 'bg-accent/15 text-accent' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <span className="text-xl leading-none" aria-hidden="true">
                {item.icon}
              </span>
              <span className="truncate">{item.label}</span>
              <span
                className={`h-1 w-1 rounded-full transition-colors duration-200 ${
                  isActive ? 'bg-accent' : 'bg-transparent'
                }`}
              />
            </button>
          );
        })}
      </div>
    </nav>
  );
}

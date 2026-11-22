import { useEffect, useState } from 'react';
import type { TelegramWebApp } from '../api/types';

export interface TelegramHook {
  webApp: TelegramWebApp | null;
  user: NonNullable<TelegramWebApp['initDataUnsafe']['user']> | null;
  isTelegram: boolean;
}

/**
 * Telegram Mini App bridge. The WebApp global is the most reliable source of
 * initData inside the in-app browser; the SDK package is imported defensively
 * so a plain desktop browser never crashes the app.
 */
export function useTelegram(): TelegramHook {
  const [webApp, setWebApp] = useState<TelegramWebApp | null>(null);

  useEffect(() => {
    const tg = window.Telegram?.WebApp ?? null;
    setWebApp(tg);

    if (tg) {
      try {
        tg.expand?.();
      } catch {
        /* older clients may not support expand() */
      }
      try {
        tg.setHeaderColor?.('#111827');
      } catch {
        /* older clients may not support setHeaderColor() */
      }
      try {
        tg.ready?.();
      } catch {
        /* older clients may not support ready() */
      }
    }

    // Optional SDK: its exports vary between versions and require an explicit
    // init() in some releases, so we only verify availability and never rely
    // on it for critical behaviour.
    void import('@telegram-apps/sdk').catch(() => undefined);
  }, []);

  return {
    webApp,
    user: webApp?.initDataUnsafe?.user ?? null,
    isTelegram: Boolean(webApp?.initData),
  };
}

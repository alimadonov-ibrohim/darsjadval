import { useCallback, useEffect, useState } from 'react';
import { ApiError, api } from '../api/client';
import type { User } from '../api/types';

export type AuthStatus = 'loading' | 'ready' | 'error';

export interface AuthState {
  status: AuthStatus;
  user: User | null;
  error: ApiError | null;
  isRegistrationRequired: boolean;
  isTelegramRequired: boolean;
  registrationMessage: string;
  botUrl: string | null;
  retry: () => void;
}

export const REGISTRATION_MESSAGE = "Avval botga /start yuborib ro'yxatdan o'ting.";

function getBotUrl(): string | null {
  const username = import.meta.env.VITE_BOT_USERNAME as string | undefined;
  if (!username) return null;
  return `https://t.me/${username.trim().replace(/^@/, '')}?start=app`;
}

export function useAuth(): AuthState {
  const [status, setStatus] = useState<AuthStatus>('loading');
  const [user, setUser] = useState<User | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [attempt, setAttempt] = useState(0);

  const retry = useCallback(() => setAttempt((value) => value + 1), []);

  useEffect(() => {
    let cancelled = false;
    setStatus('loading');
    setError(null);

    api
      .authTelegram()
      .then((response) => {
        if (cancelled) return;
        setUser(response.user);
        setStatus('ready');
      })
      .catch((reason: unknown) => {
        if (cancelled) return;
        const apiError =
          reason instanceof ApiError
            ? reason
            : new ApiError('Kirishda xatolik yuz berdi', 'AUTH_FAILED', 0);
        setError(apiError);
        setStatus('error');
      });

    return () => {
      cancelled = true;
    };
  }, [attempt]);

  return {
    status,
    user,
    error,
    isRegistrationRequired: error?.code === 'REGISTRATION_REQUIRED',
    isTelegramRequired: error?.code === 'TELEGRAM_REQUIRED',
    registrationMessage: REGISTRATION_MESSAGE,
    botUrl: getBotUrl(),
    retry,
  };
}

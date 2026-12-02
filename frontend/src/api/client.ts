import type {
  Announcement,
  ApiErrorBody,
  AttendanceResponse,
  AuthResponse,
  DaySchedule,
  GradesResponse,
  HomeworkResponse,
  NextLesson,
  OkResponse,
  QuizDetail,
  QuizListResponse,
  QuizSubmitResult,
  User,
  WeekSchedule,
} from './types';

const API_BASE = import.meta.env.VITE_API_URL || '/api/v1';
const TOKEN_KEY = 'darsjadval_token';

export type ScheduleKind = 'today' | 'tomorrow' | 'week';
export type ScheduleResponse = DaySchedule | WeekSchedule;

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(message: string, code: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.code = code;
    this.status = status;
  }
}

function readToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

function writeToken(value: string | null): void {
  try {
    if (value) {
      window.localStorage.setItem(TOKEN_KEY, value);
    } else {
      window.localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // Storage may be unavailable (private mode / restricted WebView); memory token still works.
  }
}

function getInitData(): string {
  const fromTelegram = window.Telegram?.WebApp?.initData;
  if (fromTelegram) return fromTelegram;
  const devInitData = import.meta.env.VITE_DEV_INIT_DATA as string | undefined;
  return devInitData ?? '';
}

let token: string | null = readToken();
let authPromise: Promise<AuthResponse> | null = null;

async function parseResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let body: (ApiErrorBody & { detail?: unknown }) | null = null;
    try {
      body = (await response.json()) as ApiErrorBody & { detail?: unknown };
    } catch {
      body = null;
    }
    const detail = body?.detail;
    const detailMessage = Array.isArray(detail)
      ? detail.map((item) => (item as { msg?: string })?.msg).filter(Boolean).join('; ')
      : typeof detail === 'string'
        ? detail
        : null;
    throw new ApiError(
      body?.error?.message || detailMessage || `So'rov bajarilmadi (${response.status})`,
      body?.error?.code || 'HTTP_ERROR',
      response.status,
    );
  }
  return (await response.json()) as T;
}

async function rawRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  const currentToken = token ?? readToken();
  if (currentToken && path !== '/auth/telegram') {
    headers.set('Authorization', `Bearer ${currentToken}`);
  }
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  return parseResponse<T>(response);
}

function authenticate(): Promise<AuthResponse> {
  if (!authPromise) {
    const initData = getInitData();
    if (!initData) {
      return Promise.reject(
        new ApiError(
          'Bu mini app faqat Telegram ichida ishlaydi. Bot orqali oching.',
          'TELEGRAM_REQUIRED',
          401,
        ),
      );
    }
    authPromise = rawRequest<AuthResponse>('/auth/telegram', {
      method: 'POST',
      body: JSON.stringify({ initData }),
    })
      .then((data) => {
        token = data.access_token;
        writeToken(token);
        return data;
      })
      .catch((error: unknown) => {
        authPromise = null;
        throw error;
      });
  }
  return authPromise;
}

async function request<T>(path: string, init: RequestInit = {}, retryOn401 = true): Promise<T> {
  try {
    return await rawRequest<T>(path, init);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401 && retryOn401 && path !== '/auth/telegram') {
      token = null;
      writeToken(null);
      authPromise = null;
      await authenticate();
      return rawRequest<T>(path, init);
    }
    throw error;
  }
}

function getSchedule(kind: 'week'): Promise<WeekSchedule>;
function getSchedule(kind: 'today' | 'tomorrow'): Promise<DaySchedule>;
function getSchedule(kind: ScheduleKind): Promise<ScheduleResponse> {
  return kind === 'week'
    ? request<WeekSchedule>('/schedule/week')
    : request<DaySchedule>(`/schedule/${kind}`);
}

export const api = {
  authTelegram: authenticate,
  getMe: () => request<User>('/me'),
  getSchedule,
  getNext: () => request<NextLesson>('/schedule/next'),
  getAnnouncements: () => request<Announcement[]>('/announcements'),
  getGrades: () => request<GradesResponse>('/grades'),
  getHomework: () => request<HomeworkResponse>('/homework'),
  getAttendance: () => request<AttendanceResponse>('/attendance'),
  getQuizzes: () => request<QuizListResponse>('/quiz/list'),
  getQuiz: (quizId: number) => request<QuizDetail>(`/quiz/${quizId}`),
  submitQuiz: (quizId: number, answers: Record<string, number>) =>
    request<QuizSubmitResult>(`/quiz/${quizId}/submit`, {
      method: 'POST',
      body: JSON.stringify({ answers }),
    }),
  requestClassChange: (className: string) =>
    request<OkResponse>('/profile/class-change', {
      method: 'POST',
      body: JSON.stringify({ class_name: className }),
    }),
};

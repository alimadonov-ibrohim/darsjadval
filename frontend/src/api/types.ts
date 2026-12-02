/** Backend (api/v1) contracts shared by the API client and UI. */

export interface User {
  id: number;
  telegram_id: number;
  username: string | null;
  first_name: string;
  last_name: string;
  class_name: string | null;
  class_grade: number | null;
  class_letter: string | null;
  is_admin: boolean;
  emaktab_connected: boolean;
  created_at: string | null;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  expires_in_hours: number;
  user: User;
}

export interface Lesson {
  period: number;
  subject: string;
  teacher: string;
  room: string;
  start_time: string;
  end_time: string;
  topic: string | null;
  homework: string | null;
}

export interface DaySchedule {
  class_name: string;
  date: string;
  day_name: string;
  lessons: Lesson[];
}

export interface WeekSchedule {
  class_name: string;
  days: DaySchedule[];
}

export interface NextLesson {
  class_name: string;
  date: string;
  lesson: Lesson;
  seconds_until: number;
  status: string;
}

export interface Announcement {
  id: number;
  text: string;
  author_name: string;
  target_class: string | null;
  created_at: string | null;
  has_photo: boolean;
  has_document: boolean;
}

/** eMaktab provider is disabled; items are always empty until an official API is configured. */
export interface GradeItem {
  id?: number | string;
  subject?: string;
  lesson?: string;
  grade?: number | string | null;
  value?: number | string | null;
  mark?: number | string | null;
  date?: string | null;
  created_at?: string | null;
  [key: string]: unknown;
}

export interface HomeworkItem {
  id?: number | string;
  subject?: string;
  title?: string;
  task?: string;
  description?: string;
  homework?: string | null;
  due_date?: string | null;
  deadline?: string | null;
  status?: string | null;
  completed?: boolean;
  [key: string]: unknown;
}

export interface EmaktabBase {
  connected: boolean;
  enabled: boolean;
  message: string;
}

export interface GradesResponse extends EmaktabBase {
  items: GradeItem[];
  average: number | null;
}

export interface HomeworkResponse extends EmaktabBase {
  items: HomeworkItem[];
  stats?: unknown;
}

export interface AttendanceResponse extends EmaktabBase {
  items: Array<Record<string, unknown>>;
  stats: unknown;
}

export interface OkResponse {
  ok: boolean;
}

export interface QuizItem {
  id: number;
  subject: string;
  title: string;
  status: string;
  questions: number;
  score: number | null;
  total: number | null;
}

export interface QuizListResponse {
  items: QuizItem[];
  attempts: Record<string, { score: number; total: number }>;
}

export interface QuizQuestion {
  question: string;
  options: string[];
}

export interface QuizDetail {
  id: number;
  subject: string;
  title: string;
  questions: QuizQuestion[];
}

export interface QuizAnswerDetail {
  question: string;
  selected: number | null;
  correct: number;
  is_correct: boolean;
  explanation: string;
}

export interface QuizSubmitResult {
  score: number;
  total: number;
  details: QuizAnswerDetail[];
}

export interface ApiErrorBody {
  error?: {
    code?: string;
    message?: string;
  };
}

/** Minimal shape of `window.Telegram.WebApp` used by this app. */
export interface TelegramWebApp {
  initData: string;
  initDataUnsafe: {
    user?: {
      id: number;
      first_name: string;
      last_name?: string;
      username?: string;
    } | null;
  };
  expand?: () => void;
  setHeaderColor?: (color: string) => void;
  ready?: () => void;
}

declare global {
  interface Window {
    Telegram?: { WebApp?: TelegramWebApp };
  }
}

export {};

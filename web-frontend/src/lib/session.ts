/**
 * What the browser remembers of the signed-in user.
 */
import { clearCachedData } from './queryClient';
import type { User } from '@/types';

const KEYS = {
  ACCESS_TOKEN: 'accessToken', // JWT
  REFRESH_TOKEN: 'refreshToken', // JWT
  LEGACY_TOKEN: 'authToken', // From the sign-up and Telegram endpoints
  USER: 'user',
} as const;

// Other things that belong to the user
const USER_DATA_KEYS = ['gemini_conversation_id', 'activeProfileId'];

export type Tokens = { access: string; refresh: string } | { legacy: string };

export const session = {
  start(tokens: Tokens, user: User): void {
    session.end();
    if ('legacy' in tokens) {
      localStorage.setItem(KEYS.LEGACY_TOKEN, tokens.legacy);
    } else {
      localStorage.setItem(KEYS.ACCESS_TOKEN, tokens.access);
      localStorage.setItem(KEYS.REFRESH_TOKEN, tokens.refresh);
    }
    session.setUser(user);
  },

  /** Forget the user and everything loaded for them. */
  end(): void {
    [...Object.values(KEYS), ...USER_DATA_KEYS].forEach((key) => localStorage.removeItem(key));
    clearCachedData();
  },

  isActive(): boolean {
    return session.getAuthorization() !== null;
  },

  /** Get the value of the Authorization header, or null if nobody is signed in. */
  getAuthorization(): string | null {
    const accessToken = localStorage.getItem(KEYS.ACCESS_TOKEN);
    if (accessToken) return `Bearer ${accessToken}`;
    const legacyToken = localStorage.getItem(KEYS.LEGACY_TOKEN);
    return legacyToken ? `Token ${legacyToken}` : null;
  },

  /** Get the token without its type, for where no header can be sent. Empty if nobody is signed in. */
  getToken: () => session.getAuthorization()?.split(' ')[1] ?? '',

  getAccessToken: () => localStorage.getItem(KEYS.ACCESS_TOKEN),
  setAccessToken: (token: string) => localStorage.setItem(KEYS.ACCESS_TOKEN, token),
  getRefreshToken: () => localStorage.getItem(KEYS.REFRESH_TOKEN),

  getUser(): User | null {
    try {
      return JSON.parse(localStorage.getItem(KEYS.USER) ?? 'null');
    } catch {
      return null;
    }
  },
  setUser: (user: User) => localStorage.setItem(KEYS.USER, JSON.stringify(user)),
};

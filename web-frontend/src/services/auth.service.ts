/**
 * Authentication Service
 * Handles user authentication and session management
 */
import api from '@/lib/apiClient';
import { session } from '@/lib/session';
import { API_CONFIG } from '@/config/api.config';
import type { AuthResponse, LoginCredentials, RegisterData, User } from '@/types';

interface LoginResponse {
  // JWT response
  access?: string;
  refresh?: string;
  // Legacy response
  token?: string;
  user: User;
  message?: string;
}

/** What Telegram's login widget knows about the user. */
export interface TelegramWidgetUser {
  id: number;
  first_name: string;
  last_name?: string;
  username?: string;
  photo_url?: string;
  auth_date: number;
  hash: string;
}

interface TelegramLoginResponse {
  success: boolean;
  telegram_linked: boolean;
  token?: string;
  user?: User;
  message?: string;
  action_required?: 'link_account';
}

/**
 * Add the active profile: the primary one, or else the first that is active.
 */
export function withActiveProfile(user: User): User {
  const active = user.profiles?.filter((profile) => profile.status === 'active') ?? [];
  const primaryProfile = active.find((profile) => profile.is_primary) ?? active[0];
  return { ...user, primaryProfile, primaryOrganizationId: primaryProfile?.organization };
}

class AuthService {
  /**
   * Register a new user
   */
  async register(data: RegisterData): Promise<AuthResponse> {
    const response = await api.post<{ token: string; user: User; message?: string }>(
      API_CONFIG.ENDPOINTS.AUTH.REGISTER,
      data
    );
    const user = withActiveProfile(response.user);
    session.start({ legacy: response.token }, user);

    return { token: response.token, user, message: response.message || 'Registration successful' };
  }

  /**
   * Login user
   */
  async login(credentials: LoginCredentials): Promise<AuthResponse> {
    const response = await api.post<LoginResponse>(API_CONFIG.ENDPOINTS.AUTH.LOGIN, credentials);
    const user = withActiveProfile(response.user);

    if (response.access && response.refresh) {
      session.start({ access: response.access, refresh: response.refresh }, user);
    } else if (response.token) {
      session.start({ legacy: response.token }, user);
    }

    return {
      token: response.access || response.token || '',
      user,
      message: response.message || 'Login successful',
    };
  }

  /**
   * Login with the answer of Telegram's login widget
   *
   * @returns The user, or null if the Telegram account must be linked to a CRM account first
   */
  async loginWithTelegram(telegramUser: TelegramWidgetUser): Promise<User | null> {
    const response = await api.post<TelegramLoginResponse>('/api/telegram/auth/', telegramUser);
    if (response.success && response.token && response.user) {
      session.start({ legacy: response.token }, response.user);
      return response.user;
    }
    if (response.action_required === 'link_account') {
      return null;
    }
    throw new Error(response.message || 'Authentication failed');
  }

  /**
   * Logout user
   */
  async logout(): Promise<void> {
    try {
      await api.post(API_CONFIG.ENDPOINTS.AUTH.LOGOUT, {});
    } finally {
      session.end();
    }
  }

  /**
   * Refresh user data from API
   * Fetches the latest user data including updated profiles
   */
  async refreshUser(): Promise<User> {
    const user = withActiveProfile(await api.get<User>(API_CONFIG.ENDPOINTS.AUTH.ME));
    session.setUser(user);
    return user;
  }
}

export const authService = new AuthService();

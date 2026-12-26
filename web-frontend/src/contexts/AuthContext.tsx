/**
 * Auth Context
 * The signed-in user, shared by the whole app
 */
import { createContext, useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { useNavigate } from 'react-router-dom';
import { authService, withActiveProfile } from '@/services/auth.service';
import { roleSelectionService } from '@/services/role-selection.service';
import { ROUTES } from '@/config/constants';
import { session } from '@/lib/session';
import { clearCachedData } from '@/lib/queryClient';
import { getErrorMessage } from '@/utils/errorHandling';
import type { AuthResponse, LoginCredentials, RegisterData, User } from '@/types';

export interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (credentials: LoginCredentials) => Promise<AuthResponse>;
  register: (data: RegisterData) => Promise<AuthResponse>;
  logout: () => Promise<void>;
  /** Make another profile of the user the active one, and open its dashboard. */
  switchRole: (profileId: number) => Promise<void>;
  refreshUser: () => Promise<User>;
}

export const AuthContext = createContext<AuthContextType | undefined>(undefined);

const DASHBOARDS = {
  vendor: ROUTES.DASHBOARD,
  employee: ROUTES.EMPLOYEE_DASHBOARD,
  customer: ROUTES.CLIENT_DASHBOARD,
};

/** Where to go after signing in or switching profiles. */
function getStartPage(user: User): string {
  const profile = user.primaryProfile || user.profiles?.[0];
  if (!profile || (profile.profile_type === 'vendor' && !profile.organization)) {
    // New users create their organization first
    return `${ROUTES.SETTINGS}?tab=organization&firstTime=true`;
  }
  return DASHBOARDS[profile.profile_type] ?? ROUTES.DASHBOARD;
}

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const navigate = useNavigate();
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Load the user's current data. If that fails, go on with what the browser remembers.
  useEffect(() => {
    let isCurrent = true;
    const load = async () => {
      let loadedUser: User | null = null;
      if (session.isActive()) {
        try {
          loadedUser = await authService.refreshUser();
        } catch (error) {
          console.warn('Failed to refresh user data, using cached data:', error);
          loadedUser = session.getUser();
        }
      }
      if (isCurrent) {
        setUser(loadedUser);
        setIsLoading(false);
      }
    };
    load();
    return () => {
      isCurrent = false;
    };
  }, []);

  // Pages are loaded anew when the user or profile changes, so nothing of the previous one is left
  const login = useCallback(async (credentials: LoginCredentials) => {
    const response = await authService.login(credentials);
    window.location.href = getStartPage(response.user);
    return response;
  }, []);

  const register = useCallback(async (data: RegisterData) => {
    const response = await authService.register(data);
    window.location.href = getStartPage(response.user);
    return response;
  }, []);

  const logout = useCallback(async () => {
    try {
      await authService.logout();
    } finally {
      setUser(null);
      navigate(ROUTES.LOGIN);
    }
  }, [navigate]);

  const switchRole = useCallback(async (profileId: number) => {
    try {
      const response = await roleSelectionService.selectRole(profileId);
      const updatedUser = withActiveProfile(response.user);
      session.setUser(updatedUser);
      clearCachedData();
      window.location.href = DASHBOARDS[updatedUser.primaryProfile?.profile_type ?? 'vendor'];
    } catch (error) {
      console.error('Role switch failed:', error);
      throw new Error(getErrorMessage(error, 'Failed to switch profile'));
    }
  }, []);

  const refreshUser = useCallback(async () => {
    const updatedUser = await authService.refreshUser();
    setUser(updatedUser);
    return updatedUser;
  }, []);

  const value = useMemo(
    () => ({ user, isAuthenticated: !!user, isLoading, login, register, logout, switchRole, refreshUser }),
    [user, isLoading, login, register, logout, switchRole, refreshUser]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

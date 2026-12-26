/**
 * User Profile Context
 * The active profile (vendor, employee or customer) and its organization
 */
import { createContext, useContext, useMemo, type ReactNode } from 'react';
import { useAuth } from '@/hooks/useAuth';
import type { ProfileType, UserProfile } from '@/types/auth.types';

export type { ProfileType };

export interface ProfileContextType {
  profiles: UserProfile[];
  activeProfile: UserProfile | null;
  activeProfileType: ProfileType | null;
  activeOrganizationId: number | null;
  isLoading: boolean;
  /** Load the profiles again. To switch to another profile, use `switchRole` of useAuth. */
  refreshProfiles: () => Promise<void>;
}

const ProfileContext = createContext<ProfileContextType | undefined>(undefined);

export const ProfileProvider = ({ children }: { children: ReactNode }) => {
  const { user, isLoading, refreshUser } = useAuth();

  const value = useMemo<ProfileContextType>(() => {
    const profiles = user?.profiles ?? [];
    const activeProfile = user?.primaryProfile ?? profiles.find((profile) => profile.is_primary) ?? profiles[0] ?? null;
    return {
      profiles,
      activeProfile,
      activeProfileType: activeProfile?.profile_type ?? null,
      activeOrganizationId: getOrganizationId(activeProfile),
      isLoading,
      refreshProfiles: async () => {
        try {
          await refreshUser();
        } catch (error) {
          console.error('Failed to refresh profiles:', error);
        }
      },
    };
  }, [user, isLoading, refreshUser]);

  return <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>;
};

/** The Telegram login answers with the organization's data instead of its ID. */
function getOrganizationId(profile: UserProfile | null): number | null {
  const organization = profile?.organization as number | { id: number } | null | undefined;
  return (typeof organization === 'object' ? organization?.id : organization) || null;
}

export const useProfile = (): ProfileContextType => {
  const context = useContext(ProfileContext);
  if (!context) {
    throw new Error('useProfile must be used within ProfileProvider');
  }
  return context;
};

/**
 * Permission Context
 * Provides permission checking functionality throughout the app
 */
import { createContext, useContext, useMemo, type ReactNode } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useAuth } from '@/hooks/useAuth';
import { rbacService } from '@/services/rbac.service';
import { useProfile } from './ProfileContext';
import {
  hasPermission,
  hasAnyPermission,
  hasAllPermissions,
  getResourcePermissions,
  type PermissionCheckResult,
} from '@/utils/permissions';

type PermissionCheck = { resource: string; action?: string };

interface PermissionContextType {
  /** Whether a vendor or employee may do something. False for customers. */
  canAccess: (resource: string, action?: string) => boolean;
  hasPermission: (resource: string, action?: string) => PermissionCheckResult;
  hasAnyPermission: (checks: PermissionCheck[]) => PermissionCheckResult;
  hasAllPermissions: (checks: PermissionCheck[]) => PermissionCheckResult;
  getResourcePermissions: (resource: string) => string[];
  isVendor: boolean;
  isEmployee: boolean;
  isCustomer: boolean;
  isOwner: boolean;
  userRole: string | null;
  /** Permissions like "customer:read", or "*:*" for all. */
  permissions: string[];
  isLoading: boolean;
}

const PermissionContext = createContext<PermissionContextType | undefined>(undefined);

const NO_PERMISSIONS: string[] = [];
const ALL_PERMISSIONS = ['*:*'];

/**
 * Permission Provider Component
 * Wraps app to provide permission checking
 *
 * Employees have the permissions of their role; vendors and customers have all. This
 * only decides what the app shows: the server checks permissions itself.
 */
export const PermissionProvider = ({ children }: { children: ReactNode }) => {
  const { user, isLoading: authLoading } = useAuth();
  const { activeProfile, activeOrganizationId } = useProfile();

  const profileType = activeProfile?.profile_type ?? null;
  const isVendor = profileType === 'vendor';
  const isEmployee = profileType === 'employee';
  const isCustomer = profileType === 'customer';
  const isOwner = activeProfile?.is_owner ?? false;

  const { data: employeePermissions, isLoading: permissionsLoading } = useQuery({
    queryKey: ['permissions', user?.id, activeOrganizationId, activeProfile?.id],
    queryFn: async () => {
      const { permissions } = await rbacService.getUserPermissions(user!.id, activeOrganizationId!);
      return permissions.map(({ resource, action }) => `${resource}:${action}`);
    },
    enabled: isEmployee && !!user && !!activeOrganizationId,
    meta: { persist: false },
  });

  const value = useMemo<PermissionContextType>(() => {
    let permissions = NO_PERMISSIONS;
    if (isEmployee) {
      permissions = employeePermissions ?? NO_PERMISSIONS;
    } else if (activeProfile && activeOrganizationId) {
      permissions = ALL_PERMISSIONS;
    }

    const check = (resource: string, action = 'read') => hasPermission(permissions, resource, action, isVendor, isOwner);

    return {
      canAccess: (resource, action) => (!isCustomer || isOwner) && check(resource, action).hasPermission,
      hasPermission: check,
      hasAnyPermission: (checks) => hasAnyPermission(permissions, checks, isVendor, isOwner),
      hasAllPermissions: (checks) => hasAllPermissions(permissions, checks, isVendor, isOwner),
      getResourcePermissions: (resource) => getResourcePermissions(permissions, resource),
      isVendor,
      isEmployee,
      isCustomer,
      isOwner,
      userRole: profileType,
      permissions,
      isLoading: authLoading || !activeProfile || permissionsLoading,
    };
  }, [
    activeProfile, activeOrganizationId, employeePermissions, authLoading, permissionsLoading,
    profileType, isVendor, isEmployee, isCustomer, isOwner,
  ]);

  return <PermissionContext.Provider value={value}>{children}</PermissionContext.Provider>;
};

/**
 * Hook to use permissions
 */
export const usePermissions = () => {
  const context = useContext(PermissionContext);
  if (!context) {
    throw new Error('usePermissions must be used within PermissionProvider');
  }
  return context;
};

/**
 * Component that only renders children if user has permission
 */
interface CanProps {
  access: string; // e.g., "customers", "leads:create", "settings"
  children: ReactNode;
  fallback?: ReactNode;
}

export const Can = ({ access, children, fallback = null }: CanProps) => {
  const { canAccess } = usePermissions();
  const [resource, action] = access.split(':');

  return <>{canAccess(resource, action) ? children : fallback}</>;
};

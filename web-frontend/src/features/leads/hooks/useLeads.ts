/**
 * Leads React Query Hooks
 */

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { leadService } from '@/services';
import { useProfile } from '@/contexts/ProfileContext';
import type { LeadFilters, LeadActivity } from '@/types';

/**
 * Query keys for lead-related queries
 */
export const leadKeys = {
  all: ['leads'] as const,
  lists: () => [...leadKeys.all, 'list'] as const,
  list: (filters?: LeadFilters) => [...leadKeys.lists(), { filters }] as const,
  details: () => [...leadKeys.all, 'detail'] as const,
  detail: (id: string | number) => [...leadKeys.details(), id] as const,
  activities: (id: string | number) => [...leadKeys.all, 'activities', id] as const,
  stats: () => [...leadKeys.all, 'stats'] as const,
};

/**
 * Get all leads with optional filters
 */
export function useLeads(filters?: LeadFilters) {
  const { activeOrganizationId } = useProfile();
  
  // Build filters with organization, converting null to undefined
  const filtersWithOrg = {
    ...filters,
    ...(activeOrganizationId ? { organization: activeOrganizationId } : {}),
  };
  
  return useQuery({
    queryKey: leadKeys.list(filtersWithOrg),
    queryFn: () => leadService.getLeads(filtersWithOrg),
    enabled: !!activeOrganizationId,
    refetchInterval: 10000, // Refetch every 10 seconds to pick up MCP chatbot changes
  });
}

/**
 * Get lead by ID
 */
export function useLead(id: string | number) {
  return useQuery({
    queryKey: leadKeys.detail(id),
    queryFn: () => leadService.getLead(id),
    enabled: !!id,
  });
}

/**
 * Get lead activities
 */
export function useLeadActivities(leadId: string | number) {
  return useQuery({
    queryKey: leadKeys.activities(leadId),
    queryFn: () => leadService.getLeadActivities(leadId),
    enabled: !!leadId,
  });
}

/**
 * Get lead statistics
 */
export function useLeadStats() {
  return useQuery({
    queryKey: leadKeys.stats(),
    queryFn: () => leadService.getLeadStats(),
  });
}

/**
 * Add lead activity mutation
 */
export function useAddLeadActivity() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ leadId, activity }: { leadId: string | number; activity: Partial<LeadActivity> }) =>
      leadService.addLeadActivity(leadId, activity),
    onSuccess: (_result, variables) => {
      queryClient.invalidateQueries({ queryKey: leadKeys.activities(variables.leadId) });
      queryClient.invalidateQueries({ queryKey: leadKeys.detail(variables.leadId) });
    },
  });
}

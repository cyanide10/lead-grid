/**
 * The numbers on the dashboard, of the active organization
 */
import { useProfile } from '@/contexts/ProfileContext';
import { customerService, leadService, dealService } from '@/services';
import type { DashboardStats } from '@/types';
import { getErrorStatus } from '@/utils/errorHandling';
import { useOrganizationQuery } from './useOrganizationQuery';

/** What the user may not see counts as nothing. The dashboard doesn't show it. */
const nullIfForbidden = (error: unknown): null => {
  if (getErrorStatus(error) === 403) return null;
  throw error;
};

const percentage = (part = 0, total = 0) => (total ? (part / total) * 100 : 0);

const fetchDashboardStats = async (filters: { organization?: number }): Promise<DashboardStats> => {
  const [customers, leads, deals] = await Promise.all([
    customerService.getStats(filters).catch(nullIfForbidden),
    leadService.getLeadStats(filters).catch(nullIfForbidden),
    dealService.getStats(filters).catch(nullIfForbidden),
  ]);

  return {
    customers: {
      total: customers?.total ?? 0,
      active: customers?.active ?? 0,
      growth: 0, // The server doesn't keep how many there were
    },
    leads: {
      total: leads?.totalLeads ?? 0,
      qualified: leads?.statusCounts.qualified ?? 0,
      conversion_rate: leads?.conversionRate ?? 0,
    },
    deals: {
      total: deals?.total_deals ?? 0,
      active: deals?.open ?? 0,
      won: deals?.won ?? 0,
      win_rate: percentage(deals?.won, deals?.total_deals),
    },
    revenue: {
      total: deals?.won_value ?? 0,
      pipeline_value: deals?.open_value ?? 0,
      expected: deals?.expected_revenue ?? 0,
    },
  };
};

export const useDashboardStats = () => {
  const { isLoading: profileLoading } = useProfile();
  const { data: stats, isLoading, error, refetch } = useOrganizationQuery(['dashboard-stats'], fetchDashboardStats);

  return { stats, isLoading: isLoading || profileLoading, error, refetch };
};

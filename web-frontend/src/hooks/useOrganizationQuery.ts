/**
 * Query for data of the user's active organization. Waits until the organization is known.
 */
import { useQuery, keepPreviousData, type QueryKey } from '@tanstack/react-query';
import { useProfile } from '@/contexts/ProfileContext';

interface OrganizationQueryOptions {
  /** Don't limit the answer to the active organization. */
  allOrganizations?: boolean;
  /** Keep showing the last answer while the one for other filters is loading. */
  keepPrevious?: boolean;
  /** Load it again every so many milliseconds. */
  refetchInterval?: number;
}

export function useOrganizationQuery<TFilters extends { organization?: number }, TData>(
  queryKey: QueryKey,
  queryFn: (filters: TFilters) => Promise<TData>,
  filters?: TFilters,
  { allOrganizations = false, keepPrevious = false, refetchInterval }: OrganizationQueryOptions = {}
) {
  const { activeOrganizationId } = useProfile();
  const queryFilters = {
    ...filters,
    ...(!allOrganizations && { organization: activeOrganizationId || undefined }),
  } as TFilters;

  return useQuery({
    queryKey: [...queryKey, queryFilters],
    queryFn: () => queryFn(queryFilters),
    enabled: !!activeOrganizationId,
    placeholderData: keepPrevious ? keepPreviousData : undefined,
    refetchInterval,
  });
}

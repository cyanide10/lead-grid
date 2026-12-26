/**
 * Queries for customers. Those that change them are in useCustomerMutations.
 */
import { useQuery } from '@tanstack/react-query';
import { useOrganizationQuery } from '@/hooks/useOrganizationQuery';
import type { Customer } from '@/types';
import { customerService, type CustomerFilters } from '../services/customer.service';

const NO_CUSTOMERS: Customer[] = [];

/**
 * Customers of the active organization: only active ones, unless the filters have a status.
 */
export const useCustomers = (filters?: CustomerFilters) => {
  const { data, isLoading, error, refetch } = useOrganizationQuery<CustomerFilters, Awaited<ReturnType<typeof customerService.getCustomers>>>(
    ['customers'],
    (params) => customerService.getCustomers(params),
    filters,
    { keepPrevious: true }
  );
  return { customers: data?.results ?? NO_CUSTOMERS, isLoading, error, refetch };
};

export const useCustomer = (id: number) =>
  useQuery({
    queryKey: ['customer', id],
    queryFn: () => customerService.getCustomer(id),
    enabled: !!id,
  });

/** How many customers the active organization has. */
export const useCustomerStats = () =>
  useOrganizationQuery(['customer-stats'], (filters: { organization?: number }) => customerService.getStats(filters));

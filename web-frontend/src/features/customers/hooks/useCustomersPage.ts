import { useState, useMemo, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { useCustomers, useCustomerStats } from './useCustomers';

// The most that the server sends at once. The search finds the others.
const PAGE_SIZE = 100;

/**
 * Customer statistics interface
 */
export interface CustomerStats {
  totalCustomers: number;
  activeCustomers: number;
  inactiveCustomers: number;
  totalRevenue: number;
}

/**
 * Mapped customer data for table display
 */
export interface MappedCustomer {
  id: string;
  name: string;
  email: string;
  phone: string;
  company: string;
  status: 'active' | 'inactive' | 'prospect' | 'vip';
  totalValue: number;
  lastContact: string;
  user_id?: number | null;  // For Jitsi video calls
}

/**
 * State of the customers page: the filters, the customers that match them, and the
 * dialog for a new customer, which is open at first if the dashboard asks for it.
 */
export const useCustomersPage = () => {
  const location = useLocation();
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);

  useEffect(() => {
    if (location.state?.openNewCustomer) {
      setIsCreateDialogOpen(true);
      // Clear the state to prevent dialog from reopening on refresh
      window.history.replaceState({}, document.title);
    }
  }, [location]);

  const { customers, isLoading, error, refetch } = useCustomers({
    search: searchQuery.trim() || undefined,
    status: statusFilter,
    page_size: PAGE_SIZE,
  });
  const { data: counts } = useCustomerStats();

  const stats: CustomerStats = {
    totalCustomers: counts?.total ?? 0,
    activeCustomers: counts?.active ?? 0,
    inactiveCustomers: counts?.inactive ?? 0,
    totalRevenue: 0, // The server doesn't have it
  };

  const mappedCustomers = useMemo(
    (): MappedCustomer[] =>
      customers.map((customer) => ({
        id: customer.id.toString(),
        name: customer.full_name || customer.name || 'Unknown',
        email: customer.email,
        phone: customer.phone || '',
        company: customer.company_name || '',
        status: (customer.status?.toLowerCase() || 'active') as MappedCustomer['status'],
        totalValue: customer.total_value || 0,
        lastContact: customer.updated_at || customer.created_at,
        user_id: customer.user_id || null,
      })),
    [customers]
  );

  return {
    searchQuery,
    setSearchQuery,
    statusFilter,
    setStatusFilter,
    isCreateDialogOpen,
    setIsCreateDialogOpen,
    mappedCustomers,
    stats,
    isLoading,
    error,
    refetch,
  };
};

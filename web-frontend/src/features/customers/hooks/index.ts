/**
 * Customers Feature - Hooks
 * Barrel export for all customer-related hooks
 */

export { useCustomers, useCustomer, useCustomerStats } from './useCustomers';
export { useCustomersPage } from './useCustomersPage';
export { useCustomerActions } from './useCustomerActions';
export { 
  useCreateCustomer, 
  useUpdateCustomer, 
  useDeleteCustomer,
  useDeleteCustomers,
  useActivateCustomer,
  useDeactivateCustomer
} from './useCustomerMutations';

// Re-export types
export type { MappedCustomer, CustomerStats } from './useCustomersPage';

/**
 * Mutations for customers. They tell the user how it went and reload the customers.
 */
import { useNotifyingMutation } from '@/hooks/useNotifyingMutation';
import { customerService } from '../services/customer.service';
import type { Customer } from '@/types';

const CUSTOMER_QUERIES = [['customers'], ['customer'], ['customer-stats']];

const nameOf = (customer: Customer) => customer.full_name || customer.email;

export const useCreateCustomer = () =>
  useNotifyingMutation({
    mutationFn: (data: Partial<Customer>) => customerService.createCustomer(data),
    success: (customer) => ({
      title: 'Customer created successfully',
      description: `Customer "${nameOf(customer)}" has been created.`,
    }),
    failure: { title: 'Failed to create customer', description: 'Failed to create customer. Please try again.' },
    invalidates: CUSTOMER_QUERIES,
  });

export const useUpdateCustomer = () =>
  useNotifyingMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<Customer> }) => customerService.updateCustomer(id, data),
    success: (customer) => ({
      title: 'Customer updated successfully',
      description: `Customer "${nameOf(customer)}" has been updated.`,
    }),
    failure: { title: 'Failed to update customer', description: 'Failed to update customer. Please try again.' },
    invalidates: CUSTOMER_QUERIES,
  });

export const useDeleteCustomer = () =>
  useNotifyingMutation({
    mutationFn: (id: number) => customerService.deleteCustomer(id),
    success: { title: 'Customer deleted successfully', description: 'Customer has been deleted.' },
    failure: { title: 'Failed to delete customer', description: 'Please try again.' },
    invalidates: CUSTOMER_QUERIES,
    removes: (id) => [['customer', id]],
  });

export const useDeleteCustomers = () =>
  useNotifyingMutation({
    mutationFn: (ids: number[]) => Promise.all(ids.map((id) => customerService.deleteCustomer(id))),
    success: (_, ids) => ({
      title: 'Customers deleted',
      description: `${ids.length} customer(s) deleted successfully.`,
    }),
    failure: { title: 'Error deleting customers', description: 'Some customers could not be deleted.' },
    invalidates: CUSTOMER_QUERIES,
    invalidatesOnFailure: true,
  });

export const useActivateCustomer = () =>
  useNotifyingMutation({
    mutationFn: (id: number) => customerService.activate(id),
    success: ({ customer }) => ({
      title: 'Customer activated',
      description: `Customer "${nameOf(customer)}" is now active.`,
    }),
    failure: { title: 'Failed to activate customer', description: 'Please try again.' },
    invalidates: CUSTOMER_QUERIES,
  });

export const useDeactivateCustomer = () =>
  useNotifyingMutation({
    mutationFn: (id: number) => customerService.deactivate(id),
    success: ({ customer }) => ({
      title: 'Customer deactivated',
      description: `Customer "${nameOf(customer)}" is now inactive.`,
    }),
    failure: { title: 'Failed to deactivate customer', description: 'Please try again.' },
    invalidates: CUSTOMER_QUERIES,
  });

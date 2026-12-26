import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { MappedCustomer } from './useCustomersPage';
import { useCreateCustomer, useDeleteCustomer, useDeleteCustomers } from './useCustomerMutations';
import { toaster } from '@/components/ui/toaster';
import { useProfile } from '@/contexts/ProfileContext';
import { exportData } from '@/utils';
import { transformCustomerFormData, cleanFormData } from '@/utils/formTransformers';

const notifyError = (title: string, description: string) => toaster.create({ title, description, type: 'error' });

/**
 * What the user can do on the customers page. Deleting asks for confirmation first:
 * the page shows the dialogs from deleteDialogState and bulkDeleteDialogState.
 */
export const useCustomerActions = () => {
  const navigate = useNavigate();
  const { activeOrganizationId } = useProfile();
  const [customerToDelete, setCustomerToDelete] = useState<MappedCustomer | null>(null);
  const [customersToBulkDelete, setCustomersToBulkDelete] = useState<string[]>([]);

  const createCustomer = useCreateCustomer();
  const deleteCustomer = useDeleteCustomer();
  const deleteCustomers = useDeleteCustomers();

  const confirmDelete = () => {
    if (!customerToDelete) return;
    deleteCustomer.mutate(parseInt(customerToDelete.id), { onSettled: () => setCustomerToDelete(null) });
  };

  const confirmBulkDelete = () =>
    deleteCustomers.mutate(customersToBulkDelete.map(Number), { onSettled: () => setCustomersToBulkDelete([]) });

  const handleBulkExport = (customerIds: string[], allCustomers: MappedCustomer[]) => {
    if (customerIds.length === 0) return;

    const selectedCustomers = allCustomers.filter((customer) => customerIds.includes(customer.id));
    const rows = selectedCustomers.map((customer) => ({
      ID: customer.id,
      Name: customer.name,
      Email: customer.email,
      Phone: customer.phone || '',
      Company: customer.company || '',
      Status: customer.status,
      'Total Value': customer.totalValue,
      'Last Contact': customer.lastContact,
    }));
    exportData(rows, 'customers', 'csv');

    toaster.create({
      title: 'Export successful',
      description: `${selectedCustomers.length} customer(s) exported.`,
      type: 'success',
    });
  };

  const handleCreateCustomer = (formData: any) => {
    // The server takes the organization from the active profile, so this is only a check
    if (!activeOrganizationId) {
      notifyError('Unable to create customer', 'Organization information not found. Please select a profile.');
      return;
    }

    const customer = cleanFormData(transformCustomerFormData(formData, activeOrganizationId));
    if (!customer.name) {
      notifyError('Validation Error', 'Customer name is required.');
      return;
    }
    if (!customer.email) {
      notifyError('Validation Error', 'Customer email is required.');
      return;
    }
    createCustomer.mutate(customer);
  };

  return {
    handleView: (customer: MappedCustomer) => navigate(`/customers/${customer.id}`),
    handleEdit: (customer: MappedCustomer) => navigate(`/customers/${customer.id}/edit`),
    handleDelete: setCustomerToDelete,
    handleBulkDelete: setCustomersToBulkDelete,
    handleBulkExport,
    handleCreateCustomer,
    deleteDialogState: {
      isOpen: customerToDelete !== null,
      customer: customerToDelete,
      onConfirm: confirmDelete,
      onClose: () => setCustomerToDelete(null),
    },
    bulkDeleteDialogState: {
      isOpen: customersToBulkDelete.length > 0,
      customerCount: customersToBulkDelete.length,
      onConfirm: confirmBulkDelete,
      onClose: () => setCustomersToBulkDelete([]),
    },
  };
};

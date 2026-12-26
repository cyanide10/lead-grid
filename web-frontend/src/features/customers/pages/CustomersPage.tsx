import DashboardLayout from '@/components/dashboard/DashboardLayout';
import {
  CustomersPageContent,
  CustomersPageLoading,
} from '../components';
import { ConfirmDialog, ErrorState } from '@/components/common';
import { useCustomersPage, useCustomerActions } from '../hooks';
import { toaster } from '@/components/ui/toaster';

const CustomersPage = () => {
  const {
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
  } = useCustomersPage();

  const {
    handleEdit,
    handleDelete,
    handleView,
    handleCreateCustomer,
    handleBulkDelete,
    handleBulkExport,
    deleteDialogState,
    bulkDeleteDialogState,
  } = useCustomerActions();

  // Call handler - 8x8 Video integration
  const handleCall = async (customer: { name: string; email: string }) => {
    if (!customer.email) {
      toaster.create({
        title: 'Cannot Call',
        description: `${customer.name} has no email address. A registered email is required for calls.`,
        type: 'error',
      });
      return;
    }

    const { initiateAudioCallByEmail } = await import('@/utils/videoCallHelpers');
    await initiateAudioCallByEmail(customer.email, customer.name).catch(() => {
      // The user has been told already
    });
  };

  // Error state
  if (error) {
    return (
      <DashboardLayout title="Customers">
        <ErrorState
          title="Failed to load customers"
          error={error}
          onRetry={refetch}
        />
      </DashboardLayout>
    );
  }

  // Loading state
  if (isLoading) {
    return (
      <DashboardLayout title="Customers">
        <CustomersPageLoading />
      </DashboardLayout>
    );
  }

  // Main content
  return (
    <DashboardLayout title="Customers">
      <CustomersPageContent
        mappedCustomers={mappedCustomers}
        stats={stats}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        statusFilter={statusFilter}
        onStatusChange={setStatusFilter}
        onEdit={handleEdit}
        onDelete={handleDelete}
        onView={handleView}
        onCall={handleCall}
        onBulkDelete={handleBulkDelete}
        onBulkExport={handleBulkExport}
        onAddCustomer={() => setIsCreateDialogOpen(true)}
        onCreateCustomer={handleCreateCustomer}
        isCreateDialogOpen={isCreateDialogOpen}
        onCloseCreateDialog={() => setIsCreateDialogOpen(false)}
      />

      {/* Delete Confirmation Dialog */}
      <ConfirmDialog
        isOpen={deleteDialogState.isOpen}
        onClose={deleteDialogState.onClose}
        onConfirm={deleteDialogState.onConfirm}
        title="Delete Customer"
        message={
          deleteDialogState.customer
            ? `Are you sure you want to delete ${deleteDialogState.customer.name}? This action cannot be undone.`
            : 'Are you sure you want to delete this customer?'
        }
        confirmText="Delete"
        cancelText="Cancel"
        colorScheme="red"
        isLoading={false}
      />

      {/* Bulk Delete Confirmation Dialog */}
      <ConfirmDialog
        isOpen={bulkDeleteDialogState.isOpen}
        onClose={bulkDeleteDialogState.onClose}
        onConfirm={bulkDeleteDialogState.onConfirm}
        title="Delete Multiple Customers"
        message={`Are you sure you want to delete ${bulkDeleteDialogState.customerCount} customer(s)? This action cannot be undone.`}
        confirmText="Delete All"
        cancelText="Cancel"
        colorScheme="red"
        isLoading={false}
      />
    </DashboardLayout>
  );
};

export default CustomersPage;

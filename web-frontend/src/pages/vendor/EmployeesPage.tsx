import { Box, Heading, Text } from '@chakra-ui/react';
import DashboardLayout from '@/components/dashboard/DashboardLayout';
import { RequirePermission } from '@/components/guards/RequirePermission';
import { EmployeeDialogs, EmployeesPageContent, EmployeesPageLoading } from '@/features/employees/components';
import { useEmployeesPage } from '@/features/employees/hooks/useEmployeesPage';

const EmployeesPage = () => {
  const page = useEmployeesPage();

  if (page.error) {
    return (
      <DashboardLayout title="Team">
        <Box textAlign="center" py={12}>
          <Heading size="md" color="red.600" mb={2}>
            Failed to load employees
          </Heading>
          <Text color="gray.500">{page.error.message || 'Please try again later'}</Text>
        </Box>
      </DashboardLayout>
    );
  }

  if (page.isLoading) {
    return (
      <DashboardLayout title="Team">
        <EmployeesPageLoading />
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout title="Team">
      <RequirePermission resource="employee">
        <EmployeesPageContent
          employees={page.employees}
          stats={page.stats}
          searchQuery={page.searchQuery}
          onSearchChange={page.setSearchQuery}
          statusFilter={page.statusFilter}
          onStatusChange={page.setStatusFilter}
          onEdit={page.handleEdit}
          onDelete={page.handleDelete}
          onView={page.handleView}
          onBulkDelete={page.handleBulkDelete}
          onBulkExport={page.handleBulkExport}
          onInviteEmployee={page.inviteDialogState.onOpen}
          onRoleUpdate={page.refetch}
        />
        <EmployeeDialogs page={page} />
      </RequirePermission>
    </DashboardLayout>
  );
};

export default EmployeesPage;

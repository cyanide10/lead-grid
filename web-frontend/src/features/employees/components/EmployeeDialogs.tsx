import { ConfirmDialog } from '@/components/common';
import type { useEmployeesPage } from '../hooks/useEmployeesPage';
import { InviteEmployeeDialog } from './InviteEmployeeDialog';

interface EmployeeDialogsProps {
  page: ReturnType<typeof useEmployeesPage>;
}

/** The dialogs for inviting and deleting employees, on the pages that use useEmployeesPage. */
export const EmployeeDialogs = ({ page }: EmployeeDialogsProps) => {
  const { inviteDialogState, deleteDialogState, bulkDeleteDialogState } = page;
  const { employee } = deleteDialogState;

  return (
    <>
      <InviteEmployeeDialog
        isOpen={inviteDialogState.isOpen}
        onClose={inviteDialogState.onClose}
        onSuccess={page.refetch}
      />
      <ConfirmDialog
        isOpen={deleteDialogState.isOpen}
        onClose={deleteDialogState.onClose}
        onConfirm={deleteDialogState.onConfirm}
        title="Delete Employee"
        message={
          employee
            ? `Are you sure you want to delete ${employee.full_name}? This action cannot be undone.`
            : 'Are you sure you want to delete this employee?'
        }
        confirmText="Delete"
      />
      <ConfirmDialog
        isOpen={bulkDeleteDialogState.isOpen}
        onClose={bulkDeleteDialogState.onClose}
        onConfirm={bulkDeleteDialogState.onConfirm}
        title="Delete Multiple Employees"
        message={`Are you sure you want to delete ${bulkDeleteDialogState.employeeCount} employee(s)? This action cannot be undone.`}
        confirmText="Delete All"
      />
    </>
  );
};

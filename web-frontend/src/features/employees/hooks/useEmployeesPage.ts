import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { toaster } from '@/components/ui/toaster';
import { useNotifyingMutation } from '@/hooks/useNotifyingMutation';
import { exportData } from '@/utils';
import { employeeService, type Employee } from '../services/employee.service';
import { useEmployees } from './useEmployees';

// The most that the server sends at once
const PAGE_SIZE = 100;

/**
 * State of a page with the organization's employees: the filters, the employees that match
 * them, and what the user can do with them. Deleting asks for confirmation first: the page
 * shows the dialogs from deleteDialogState and bulkDeleteDialogState.
 */
export const useEmployeesPage = () => {
  const navigate = useNavigate();
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [isInviteDialogOpen, setIsInviteDialogOpen] = useState(false);
  const [employeeToDelete, setEmployeeToDelete] = useState<Employee | null>(null);
  const [employeesToBulkDelete, setEmployeesToBulkDelete] = useState<string[]>([]);

  const { employees, isLoading, error, refetch } = useEmployees({ page_size: PAGE_SIZE });

  const filteredEmployees = useMemo(() => {
    const search = searchQuery.toLowerCase();
    return employees.filter(
      (employee) =>
        (statusFilter === 'all' || employee.status === statusFilter) &&
        [employee.full_name, employee.email, employee.department].some((text) =>
          (text ?? '').toLowerCase().includes(search)
        )
    );
  }, [employees, searchQuery, statusFilter]);

  const stats = useMemo(
    () => ({
      total: employees.length,
      active: employees.filter((employee) => employee.status === 'active').length,
      departments: new Set(employees.map((employee) => employee.department).filter(Boolean)).size,
    }),
    [employees]
  );

  const deleteEmployee = useNotifyingMutation({
    mutationFn: (employee: Employee) => employeeService.deleteEmployee(employee.id),
    success: (_, employee) => ({ title: 'Employee deleted', description: `${employee.full_name} has been removed.` }),
    failure: { title: 'Failed to delete employee', description: 'Please try again.' },
    invalidates: [['employees']],
  });

  const deleteEmployees = useNotifyingMutation({
    mutationFn: (ids: string[]) => Promise.all(ids.map((id) => employeeService.deleteEmployee(parseInt(id)))),
    success: (_, ids) => ({ title: 'Employees deleted', description: `${ids.length} employee(s) have been removed.` }),
    failure: { title: 'Failed to delete employees', description: 'Please try again.' },
    invalidates: [['employees']],
    invalidatesOnFailure: true, // Some may be gone
  });

  const handleBulkExport = (employeeIds: string[]) => {
    if (employeeIds.length === 0) return;

    const selectedEmployees = filteredEmployees.filter((employee) => employeeIds.includes(employee.id.toString()));
    if (selectedEmployees.length === 0) {
      toaster.create({
        title: 'Export unavailable',
        description: 'No matching employees found for export. Please refresh and try again.',
        type: 'warning',
      });
      return;
    }

    const rows = selectedEmployees.map((employee) => ({
      ID: employee.id,
      Name: employee.full_name,
      Email: employee.email,
      Phone: employee.phone || '',
      Department: employee.department || '',
      Status: employee.status,
      Role: employee.role_name || '',
      'Job Title': employee.job_title || '',
    }));
    exportData(rows, 'employees', 'csv');

    toaster.create({
      title: 'Export complete',
      description: `${selectedEmployees.length} employee(s) exported successfully.`,
      type: 'success',
    });
  };

  return {
    employees: filteredEmployees,
    stats,
    isLoading,
    error,
    refetch,
    searchQuery,
    setSearchQuery,
    statusFilter,
    setStatusFilter,
    handleView: (employee: Employee) => navigate(`/employees/${employee.id}`),
    handleEdit: (employee: Employee) => navigate(`/employees/${employee.id}/edit`),
    handleDelete: setEmployeeToDelete,
    handleBulkDelete: setEmployeesToBulkDelete,
    handleBulkExport,
    inviteDialogState: {
      isOpen: isInviteDialogOpen,
      onOpen: () => setIsInviteDialogOpen(true),
      onClose: () => setIsInviteDialogOpen(false),
    },
    deleteDialogState: {
      isOpen: employeeToDelete !== null,
      employee: employeeToDelete,
      // The dialog stays open if it fails, to try again
      onConfirm: () => {
        if (employeeToDelete) {
          deleteEmployee.mutate(employeeToDelete, { onSuccess: () => setEmployeeToDelete(null) });
        }
      },
      onClose: () => setEmployeeToDelete(null),
    },
    bulkDeleteDialogState: {
      isOpen: employeesToBulkDelete.length > 0,
      employeeCount: employeesToBulkDelete.length,
      onConfirm: () =>
        deleteEmployees.mutate(employeesToBulkDelete, { onSuccess: () => setEmployeesToBulkDelete([]) }),
      onClose: () => setEmployeesToBulkDelete([]),
    },
  };
};

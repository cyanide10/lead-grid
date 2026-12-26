/**
 * Mutations for employees. They tell the user how it went and reload the employees.
 *
 * Usage:
 * const inviteEmployee = useInviteEmployee();
 * inviteEmployee.mutate({ email: 'john@example.com', first_name: 'John', last_name: 'Doe' });
 */
import { useNotifyingMutation } from '@/hooks/useNotifyingMutation';
import { employeeService, type Employee, type InviteEmployeeRequest } from '../services/employee.service';

const EMPLOYEE_QUERIES = [['employees']];

export const useCreateEmployee = () =>
  useNotifyingMutation({
    mutationFn: (data: Partial<Employee>) => employeeService.createEmployee(data),
    success: (employee) => ({
      title: 'Employee created',
      description: `Employee "${employee.full_name}" has been created successfully.`,
    }),
    failure: { title: 'Error creating employee', description: 'Failed to create employee. Please try again.' },
    invalidates: EMPLOYEE_QUERIES,
  });

export const useUpdateEmployee = () =>
  useNotifyingMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<Employee> }) => employeeService.updateEmployee(id, data),
    success: (employee) => ({
      title: 'Employee updated',
      description: `Employee "${employee.full_name}" has been updated successfully.`,
    }),
    failure: { title: 'Error updating employee', description: 'Failed to update employee. Please try again.' },
    invalidates: EMPLOYEE_QUERIES,
  });

export const useDeleteEmployee = () =>
  useNotifyingMutation({
    mutationFn: (id: number) => employeeService.deleteEmployee(id),
    success: { title: 'Employee deleted', description: 'Employee has been deleted successfully.' },
    failure: { title: 'Error deleting employee', description: 'Failed to delete employee. Please try again.' },
    invalidates: EMPLOYEE_QUERIES,
  });

/** Create the employee, and a user account if they have none. The user is shown its temporary password. */
export const useInviteEmployee = () =>
  useNotifyingMutation({
    mutationFn: (data: InviteEmployeeRequest) => employeeService.inviteEmployee(data),
    success: ({ employee, temporary_password }) => ({
      title: 'Employee invited',
      description:
        `Invitation sent to ${employee.email}.` +
        (temporary_password ? ` Temporary password: ${temporary_password}` : ''),
      duration: 10000,
    }),
    failure: { title: 'Error inviting employee', description: 'Failed to invite employee. Please try again.' },
    invalidates: EMPLOYEE_QUERIES,
  });

export const useTerminateEmployee = () =>
  useNotifyingMutation({
    mutationFn: ({ id, terminationDate }: { id: number; terminationDate?: string }) =>
      employeeService.terminateEmployee(id, terminationDate),
    success: ({ employee }) => ({
      title: 'Employee terminated',
      description: `${employee.full_name} has been terminated.`,
    }),
    failure: { title: 'Error terminating employee', description: 'Failed to terminate employee. Please try again.' },
    invalidates: EMPLOYEE_QUERIES,
  });

export const useActivateEmployee = () =>
  useNotifyingMutation({
    mutationFn: (id: number) => employeeService.updateEmployee(id, { status: 'active' }),
    success: (employee) => ({
      title: 'Employee activated',
      description: `${employee.full_name} has been activated.`,
    }),
    failure: { title: 'Error activating employee', description: 'Failed to activate employee.' },
    invalidates: EMPLOYEE_QUERIES,
  });

export const useDeactivateEmployee = () =>
  useNotifyingMutation({
    mutationFn: (id: number) => employeeService.updateEmployee(id, { status: 'inactive' }),
    success: (employee) => ({
      title: 'Employee deactivated',
      description: `${employee.full_name} has been deactivated.`,
    }),
    failure: { title: 'Error deactivating employee', description: 'Failed to deactivate employee.' },
    invalidates: EMPLOYEE_QUERIES,
  });

/**
 * Queries for employees. Those that change them are in useEmployeeMutations.
 */
import { useQuery } from '@tanstack/react-query';
import { useOrganizationQuery } from '@/hooks/useOrganizationQuery';
import { employeeService, type Employee, type EmployeeFilters } from '../services/employee.service';

const NO_EMPLOYEES: Employee[] = [];

/** Employees of the active organization. */
export const useEmployees = (filters?: EmployeeFilters) => {
  const { data, isLoading, error, refetch } = useOrganizationQuery<EmployeeFilters, Employee[]>(
    ['employees'],
    (params) => employeeService.getEmployees(params),
    filters
  );
  return { employees: data ?? NO_EMPLOYEES, isLoading, error, refetch };
};

export const useEmployee = (id: number) =>
  useQuery({
    queryKey: ['employees', id],
    queryFn: () => employeeService.getEmployee(id),
    enabled: !!id,
  });

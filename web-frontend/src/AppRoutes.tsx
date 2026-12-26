import type { ReactNode } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { ProtectedRoute } from './components/auth';
import { PermissionRoute } from './components/guards/PermissionRoute';
import { ActivitiesPage, ActivityDetailPage, EditActivityPage } from './features/activities';
import { CustomerDetailPage, CustomersPage, EditCustomerPage } from './features/customers';
import { DealDetailPage, EditDealPage, SalesPage } from './features/deals';
import { IssueDetailPage, IssuesPage } from './features/issues';
import { EditLeadPage, LeadDetailPage } from './features/leads';
import { ClientMessagesPage, MessagesPage } from './features/messages/pages';
import ClientDashboardPage from './pages/ClientDashboardPage';
import ClientIssuesPage from './pages/ClientIssuesPage';
import ClientOrderDetailPage from './pages/ClientOrderDetailPage';
import ClientOrdersPage from './pages/ClientOrdersPage';
import ClientSettingsPage from './pages/ClientSettingsPage';
import ClientVendorsPage from './pages/ClientVendorsPage';
import DashboardPage from './pages/DashboardPage';
import LoginPage from './pages/LoginPage';
import NotFoundPage from './pages/NotFoundPage';
import PermissionDebugPage from './pages/PermissionDebugPage';
import SettingsPage from './pages/SettingsPage';
import SignupPage from './pages/SignupPage';
import VerifyTelegramPage from './pages/VerifyTelegramPage';
import ClientIssueDetailPage from './pages/customer/ClientIssueDetailPage';
import EmployeeDashboardPage from './pages/employee/EmployeeDashboardPage';
import EmployeeSettingsPage from './pages/employee/EmployeeSettingsPage';
import EmployeeTasksPage from './pages/employee/EmployeeTasksPage';
import EditEmployeePage from './pages/vendor/EditEmployeePage';
import EmployeeDetailPage from './pages/vendor/EmployeeDetailPage';
import EmployeesPage from './pages/vendor/EmployeesPage';
import TeamPage from './pages/vendor/TeamPage';

type Profile = 'vendor' | 'employee' | 'customer';

interface ProtectedPage {
  path: string;
  page: ReactNode;
  /** Who can open it: users whose active profile is one of these. */
  profiles: Profile[];
  /** What they also need, such as "customer:read". Without it they go to the dashboard. */
  permission?: `${string}:${string}`;
}

const STAFF: Profile[] = ['vendor', 'employee'];

const PROTECTED_PAGES: ProtectedPage[] = [
  // Vendors and employees
  { path: '/dashboard', page: <DashboardPage />, profiles: STAFF },
  { path: '/customers', page: <CustomersPage />, profiles: STAFF, permission: 'customer:read' },
  { path: '/customers/:id', page: <CustomerDetailPage />, profiles: STAFF, permission: 'customer:read' },
  { path: '/customers/:id/edit', page: <EditCustomerPage />, profiles: STAFF, permission: 'customer:update' },
  { path: '/sales', page: <SalesPage />, profiles: STAFF, permission: 'order:read' },
  { path: '/deals/:id', page: <DealDetailPage />, profiles: STAFF },
  { path: '/deals/:id/edit', page: <EditDealPage />, profiles: STAFF },
  { path: '/leads/:id', page: <LeadDetailPage />, profiles: STAFF },
  { path: '/leads/:id/edit', page: <EditLeadPage />, profiles: STAFF },
  { path: '/activities', page: <ActivitiesPage />, profiles: STAFF, permission: 'activity:read' },
  { path: '/activities/:id', page: <ActivityDetailPage />, profiles: STAFF, permission: 'activity:read' },
  { path: '/activities/:id/edit', page: <EditActivityPage />, profiles: STAFF, permission: 'activity:update' },
  { path: '/issues', page: <IssuesPage />, profiles: STAFF, permission: 'issue:read' },
  { path: '/issues/:id', page: <IssueDetailPage />, profiles: STAFF, permission: 'issue:read' },
  { path: '/issues/:id/edit', page: <IssueDetailPage />, profiles: STAFF, permission: 'issue:update' },
  { path: '/employees', page: <EmployeesPage />, profiles: ['vendor'], permission: 'employee:read' },
  { path: '/team', page: <TeamPage />, profiles: ['vendor'], permission: 'employee:read' },
  { path: '/employees/:id', page: <EmployeeDetailPage />, profiles: STAFF },
  { path: '/employees/:id/edit', page: <EditEmployeePage />, profiles: STAFF },
  { path: '/settings', page: <SettingsPage />, profiles: STAFF },
  { path: '/messages', page: <MessagesPage />, profiles: [...STAFF, 'customer'] },
  { path: '/debug/permissions', page: <PermissionDebugPage />, profiles: STAFF },

  // Employees
  { path: '/employee/dashboard', page: <EmployeeDashboardPage />, profiles: ['employee'] },
  { path: '/employee/tasks', page: <EmployeeTasksPage />, profiles: ['employee'] },
  { path: '/employee/activities', page: <ActivitiesPage />, profiles: ['employee'] },
  { path: '/employee/customers', page: <CustomersPage />, profiles: ['employee'] },
  { path: '/employee/settings', page: <EmployeeSettingsPage />, profiles: ['employee'] },

  // Customers
  { path: '/client/dashboard', page: <ClientDashboardPage />, profiles: ['customer'] },
  { path: '/client/vendors', page: <ClientVendorsPage />, profiles: ['customer'] },
  { path: '/client/orders', page: <ClientOrdersPage />, profiles: ['customer'] },
  { path: '/client/orders/:id', page: <ClientOrderDetailPage />, profiles: ['customer'] },
  { path: '/client/issues', page: <ClientIssuesPage />, profiles: ['customer'] },
  { path: '/client/issues/:id', page: <ClientIssueDetailPage />, profiles: ['customer'] },
  { path: '/client/messages', page: <ClientMessagesPage />, profiles: ['customer'] },
  { path: '/client/settings', page: <ClientSettingsPage />, profiles: ['customer'] },
];

function protect({ page, profiles, permission }: ProtectedPage) {
  const [resource, action] = permission?.split(':') ?? [];
  return (
    <ProtectedRoute allowedProfiles={profiles}>
      {permission ? (
        <PermissionRoute resource={resource} action={action} redirectTo="/dashboard">
          {page}
        </PermissionRoute>
      ) : (
        page
      )}
    </ProtectedRoute>
  );
}

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/login" replace />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/signup" element={<SignupPage />} />
      <Route path="/verify-telegram" element={<VerifyTelegramPage />} />
      {PROTECTED_PAGES.map((route) => (
        <Route key={route.path} path={route.path} element={protect(route)} />
      ))}
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

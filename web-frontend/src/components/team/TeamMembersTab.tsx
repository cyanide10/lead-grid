/**
 * Team Members Tab - Manages team members/employees
 */
import { Box, VStack, HStack, SimpleGrid, Text, Stack, Input } from '@chakra-ui/react';
import { FiUserPlus, FiSearch } from 'react-icons/fi';
import { StandardButton, StandardCard } from '@/components/common';
import CustomSelect from '@/components/ui/CustomSelect';
import { EmployeeDialogs } from '@/features/employees/components/EmployeeDialogs';
import EmployeeTable from '@/features/employees/components/EmployeeTable';
import { useEmployeesPage } from '@/features/employees/hooks/useEmployeesPage';

export const TeamMembersTab = () => {
  const page = useEmployeesPage();
  const { stats, error } = page;

  if (page.isLoading) {
    return (
      <VStack gap={5} align="stretch">
        <Text>Loading team members...</Text>
      </VStack>
    );
  }

  if (error) {
    return (
      <Box textAlign="center" py={12}>
        <Text color="red.600" fontWeight="semibold" mb={2}>
          Failed to load team members
        </Text>
        <Text color="gray.500">
          {error.message || 'Please try again later'}
        </Text>
      </Box>
    );
  }

  return (
    <VStack gap={5} align="stretch">
      {/* Action Button */}
      <HStack justify="flex-end">
        <StandardButton
          variant="primary"
          leftIcon={<FiUserPlus />}
          onClick={page.inviteDialogState.onOpen}
        >
          Invite Employee
        </StandardButton>
      </HStack>

      {/* Stats Cards */}
      <SimpleGrid columns={{ base: 1, md: 3 }} gap={5}>
        <StandardCard>
          <VStack align="start" gap={2}>
            <Text fontSize="sm" color="gray.600" fontWeight="medium" textTransform="uppercase" letterSpacing="wider">
              Total Employees
            </Text>
            <Text fontSize="3xl" fontWeight="bold" color="gray.900">
              {stats.total}
            </Text>
          </VStack>
        </StandardCard>

        <StandardCard>
          <VStack align="start" gap={2}>
            <Text fontSize="sm" color="gray.600" fontWeight="medium" textTransform="uppercase" letterSpacing="wider">
              Active
            </Text>
            <Text fontSize="3xl" fontWeight="bold" color="green.600">
              {stats.active}
            </Text>
          </VStack>
        </StandardCard>

        <StandardCard>
          <VStack align="start" gap={2}>
            <Text fontSize="sm" color="gray.600" fontWeight="medium" textTransform="uppercase" letterSpacing="wider">
              Departments
            </Text>
            <Text fontSize="3xl" fontWeight="bold" color="purple.600">
              {stats.departments}
            </Text>
          </VStack>
        </StandardCard>
      </SimpleGrid>

      {/* Filters */}
      <Stack
        direction={{ base: 'column', md: 'row' }}
        gap={3}
        justify="space-between"
        align={{ base: 'stretch', md: 'center' }}
      >
        <HStack gap={3} flex="1" flexWrap={{ base: 'wrap', md: 'nowrap' }}>
          {/* Search */}
          <Box position="relative" flex="1" minW={{ base: '100%', md: '300px' }}>
            <Box
              position="absolute"
              left="12px"
              top="50%"
              transform="translateY(-50%)"
              pointerEvents="none"
              color="gray.400"
            >
              <FiSearch size={20} />
            </Box>
            <Input
              placeholder="Search by name, email, or department..."
              value={page.searchQuery}
              onChange={(e) => page.setSearchQuery(e.target.value)}
              pl="40px"
              h="40px"
              borderRadius="lg"
            />
          </Box>

          {/* Status Filter */}
          <CustomSelect
            value={page.statusFilter}
            onChange={page.setStatusFilter}
            options={[
              { value: 'all', label: 'All Status' },
              { value: 'active', label: 'Active' },
              { value: 'inactive', label: 'Inactive' },
              { value: 'on-leave', label: 'On Leave' },
              { value: 'terminated', label: 'Terminated' },
            ]}
            width={{ base: '100%', md: 'auto' }}
            minWidth="160px"
            accentColor="purple"
          />
        </HStack>
      </Stack>

      {/* Employee Table */}
      <EmployeeTable
        employees={page.employees}
        onEdit={page.handleEdit}
        onDelete={page.handleDelete}
        onView={page.handleView}
        onBulkDelete={page.handleBulkDelete}
        onBulkExport={page.handleBulkExport}
        onRoleUpdate={page.refetch}
      />

      <EmployeeDialogs page={page} />
    </VStack>
  );
};


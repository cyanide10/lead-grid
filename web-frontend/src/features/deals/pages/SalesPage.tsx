import { useState } from 'react';
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
  type DragEndEvent,
} from '@dnd-kit/core';
import { sortableKeyboardCoordinates } from '@dnd-kit/sortable';
import {
  Box,
  Button,
  Grid,
  HStack,
  Heading,
  Input,
  Spinner,
  Stack,
  Text,
  VStack,
} from '@chakra-ui/react';
import { FiAward, FiDollarSign, FiPlus, FiSearch, FiTarget, FiTrendingUp } from 'react-icons/fi';
import DashboardLayout from '@/components/dashboard/DashboardLayout';
import CustomSelect from '@/components/ui/CustomSelect';
import { CreateLeadDialog } from '@/features/leads/components';
import { useSalesPage } from '@/hooks/useSalesPage';
import { formatCurrency } from '@/utils';
import { DraggedCard, StageColumn } from '../components/SalesBoard';

const SalesPage = () => {
  const {
    columns,
    board,
    deals,
    leads,
    owners,
    stats,
    permissions,
    isLoading,
    searchQuery,
    setSearchQuery,
    ownerFilter,
    setOwnerFilter,
    stageFilter,
    setStageFilter,
    findItem,
    handleDrop,
    moveLeadToColumn,
    handleViewDeal,
    handleViewLead,
    handleEditLead,
    handleDeleteLead,
    createDialogState,
  } = useSalesPage();
  const [draggedId, setDraggedId] = useState<string | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: {
        distance: 8, // Require 8px of movement before drag starts (allows button clicks)
      },
    }),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    })
  );

  const handleDragEnd = ({ active, over }: DragEndEvent) => {
    setDraggedId(null);
    if (over) handleDrop(String(active.id), String(over.id));
  };

  const leadActions = {
    onView: permissions.canRead ? handleViewLead : undefined,
    onEdit: permissions.canUpdate ? handleEditLead : undefined,
    onDelete: permissions.canDelete ? handleDeleteLead : undefined,
    onMove: moveLeadToColumn,
  };

  if (isLoading) {
    return (
      <DashboardLayout title="Sales Pipeline">
        <Box display="flex" justifyContent="center" alignItems="center" minH="60vh">
          <VStack gap={4}>
            <Spinner size="xl" color="purple.500" />
            <Text fontSize="md" color="gray.600">
              Loading sales pipeline...
            </Text>
          </VStack>
        </Box>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout title="Sales Pipeline">
      <DndContext
        sensors={sensors}
        collisionDetection={closestCenter}
        onDragStart={({ active }) => setDraggedId(String(active.id))}
        onDragEnd={handleDragEnd}
        onDragCancel={() => setDraggedId(null)}
      >
        <VStack align="stretch" gap={5}>
          {/* Page Header */}
          <Box>
            <Heading size="2xl" mb={2}>
              Sales Pipeline
            </Heading>
            <Text color="gray.600" fontSize="sm">
              Manage deals and leads through every stage of your sales process. Drag and drop to move items between stages.
            </Text>
          </Box>

          {/* Stats Overview */}
          <Grid
            templateColumns={{ base: '1fr', md: 'repeat(2, 1fr)', lg: 'repeat(4, 1fr)' }}
            gap={5}
          >
            {/* Total Pipeline Value */}
            <Box
              bg="white"
              borderRadius="xl"
              boxShadow="sm"
              p={{ base: 5, md: 6 }}
              borderWidth="1px"
              borderColor="gray.200"
            >
              <HStack justify="space-between" align="start" mb={4}>
                <VStack align="start" gap={1} flex={1}>
                  <Text fontSize="sm" fontWeight="semibold" color="gray.600">
                    Pipeline Value
                  </Text>
                  <Heading size={{ base: '3xl', md: '4xl' }} color="gray.900">
                    {formatCurrency(stats.pipelineValue)}
                  </Heading>
                </VStack>
                <Box p={3.5} bg="blue.100" borderRadius="lg">
                  <FiDollarSign size={24} color="var(--blue-600)" />
                </Box>
              </HStack>
            </Box>

            {/* Open Deals */}
            <Box
              bg="white"
              borderRadius="xl"
              boxShadow="sm"
              p={{ base: 5, md: 6 }}
              borderWidth="1px"
              borderColor="gray.200"
            >
              <HStack justify="space-between" align="start" mb={4}>
                <VStack align="start" gap={1} flex={1}>
                  <Text fontSize="sm" fontWeight="semibold" color="gray.600">
                    Open Deals
                  </Text>
                  <Heading size={{ base: '3xl', md: '4xl' }} color="gray.900">
                    {stats.open}
                  </Heading>
                </VStack>
                <Box p={3.5} bg="purple.100" borderRadius="lg">
                  <FiTarget size={24} color="var(--purple-600)" />
                </Box>
              </HStack>
            </Box>

            {/* Won Deals */}
            <Box
              bg="white"
              borderRadius="xl"
              boxShadow="sm"
              p={{ base: 5, md: 6 }}
              borderWidth="1px"
              borderColor="gray.200"
            >
              <HStack justify="space-between" align="start" mb={4}>
                <VStack align="start" gap={1} flex={1}>
                  <Text fontSize="sm" fontWeight="semibold" color="gray.600">
                    Closed Won
                  </Text>
                  <Heading size={{ base: '3xl', md: '4xl' }} color="gray.900">
                    {stats.won}
                  </Heading>
                </VStack>
                <Box p={3.5} bg="green.100" borderRadius="lg">
                  <FiAward size={24} color="var(--green-600)" />
                </Box>
              </HStack>
              <Text fontSize="sm" color="gray.500">
                {formatCurrency(stats.wonValue)} revenue
              </Text>
            </Box>

            {/* Win Rate */}
            <Box
              bg="white"
              borderRadius="xl"
              boxShadow="sm"
              p={{ base: 5, md: 6 }}
              borderWidth="1px"
              borderColor="gray.200"
            >
              <HStack justify="space-between" align="start" mb={4}>
                <VStack align="start" gap={1} flex={1}>
                  <Text fontSize="sm" fontWeight="semibold" color="gray.600">
                    Win Rate
                  </Text>
                  <Heading size={{ base: '3xl', md: '4xl' }} color="gray.900">
                    {stats.winRate}%
                  </Heading>
                </VStack>
                <Box p={3.5} bg="orange.100" borderRadius="lg">
                  <FiTrendingUp size={24} color="var(--orange-600)" />
                </Box>
              </HStack>
            </Box>
          </Grid>

          {/* Filters and Actions Bar */}
          <Stack
            direction={{ base: 'column', md: 'row' }}
            gap={4}
            justifyContent="space-between"
            alignItems={{ base: 'stretch', md: 'center' }}
          >
            {/* Search and Filter */}
            <Stack direction={{ base: 'column', sm: 'row' }} gap={3} flex="1">
              <Box position="relative" flex="1" maxW={{ base: '100%', md: '400px' }}>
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
                  placeholder="Search deals, leads, or customers..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  pl="40px"
                  h="40px"
                  borderRadius="lg"
                />
              </Box>

              <CustomSelect
                value={stageFilter}
                onChange={setStageFilter}
                options={[
                  { value: 'all', label: 'All Stages' },
                  ...columns.map((column) => ({ value: column.key, label: column.label })),
                ]}
                width={{ base: '100%', sm: '180px' }}
                accentColor="purple"
              />

              <CustomSelect
                value={ownerFilter}
                onChange={setOwnerFilter}
                options={[
                  { value: 'all', label: 'All Employees' },
                  ...owners.map((owner) => ({ value: owner, label: owner })),
                ]}
                width={{ base: '100%', sm: '200px' }}
                accentColor="purple"
              />
            </Stack>

            {/* Action Buttons */}
            <HStack gap={2}>
              {/* Show New Lead button - vendors always have access, employees need permission */}
              {permissions.canCreate && (
                <Button colorPalette="purple" h="40px" onClick={createDialogState.onOpen}>
                  <FiPlus />
                  <Box ml={2}>New Lead</Box>
                </Button>
              )}
            </HStack>
          </Stack>

          {/* Pipeline Kanban Board */}
          <Box>
            <Box mb={4}>
              <Heading size="lg" color="gray.900" mb={1}>
                Pipeline Board
              </Heading>
              <Text fontSize="sm" color="gray.600">
                {deals.length} {deals.length === 1 ? 'deal' : 'deals'} 
                {leads.length > 0 && `, ${leads.length} ${leads.length === 1 ? 'lead' : 'leads'}`}
                {searchQuery || ownerFilter !== 'all' || stageFilter !== 'all' ? ' (filtered)' : ''}
              </Text>
            </Box>
            
            {/* Pipeline Grid with Drag and Drop */}
            <Box
              overflowX="auto"
              pb={4}
              css={{
                '&::-webkit-scrollbar': {
                  height: '12px',
                },
                '&::-webkit-scrollbar-track': {
                  background: '#e2e8f0',
                  borderRadius: '10px',
                  marginLeft: '4px',
                  marginRight: '4px',
                },
                '&::-webkit-scrollbar-thumb': {
                  background: '#805ad5',
                  borderRadius: '10px',
                  border: '2px solid #e2e8f0',
                  cursor: 'grab',
                },
                '&::-webkit-scrollbar-thumb:hover': {
                  background: '#6b46c1',
                },
                '&::-webkit-scrollbar-thumb:active': {
                  background: '#553c9a',
                  cursor: 'grabbing',
                },
                // For Firefox
                scrollbarWidth: 'auto',
                scrollbarColor: '#805ad5 #e2e8f0',
              }}
            >
              <HStack
                align="start"
                gap={4}
                minW={{ base: 'max-content', xl: 'auto' }}
                pb={2}
              >
                {board.map((column) => (
                  <StageColumn
                    key={column.column.key}
                    {...column}
                    columns={columns}
                    onDealClick={handleViewDeal}
                    leadActions={leadActions}
                  />
                ))}
              </HStack>
            </Box>
          </Box>

          {/* Drag Overlay */}
          <DragOverlay>{draggedId && <DraggedCard {...findItem(draggedId)} />}</DragOverlay>
        </VStack>
      </DndContext>
      
      {/* Create Lead Dialog - Outside DndContext to avoid conflicts */}
      <CreateLeadDialog
        isOpen={createDialogState.isOpen}
        onClose={createDialogState.onClose}
        onSubmit={createDialogState.onSubmit}
        isLoading={createDialogState.isSubmitting}
      />
    </DashboardLayout>
  );
};

export default SalesPage;

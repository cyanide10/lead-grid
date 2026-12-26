/**
 * The columns of the sales page, with cards for deals and leads that can be dragged between them
 */
import { useState } from 'react';
import { useDroppable } from '@dnd-kit/core';
import { SortableContext, useSortable, verticalListSortingStrategy } from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import { Badge, Box, Button, HStack, Text, VStack } from '@chakra-ui/react';
import {
  FiAward,
  FiCalendar,
  FiEdit,
  FiEye,
  FiTarget,
  FiTrash2,
  FiTrendingUp,
  FiUser,
} from 'react-icons/fi';
import { dealItemId, leadItemId, valueOfDeals, valueOfLeads } from '@/hooks/useSalesPage';
import type { Deal } from '@/types';
import type { Lead } from '@/types/lead.types';
import { formatCurrency, formatDate } from '@/utils';
import { findColumn, type BoardColumn } from '../utils/salesBoard';

const COLUMN_ICONS = {
  lead: FiTarget,
  qualified: FiUser,
  proposal: FiCalendar,
  negotiation: FiTrendingUp,
  'closed-won': FiAward,
  'closed-lost': FiTarget,
};

/** Props that make a box a card that can be dragged. */
const useCard = (id: string) => {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id });
  return {
    ref: setNodeRef,
    style: {
      transform: CSS.Transform.toString(transform),
      transition,
      opacity: isDragging ? 0.85 : 1, // Less opacity change so buttons remain visible during drag
    },
    ...attributes,
    ...listeners,
  };
};

/** Buttons in a card shouldn't start dragging it. */
const notDraggable = {
  onPointerDown: (e: React.PointerEvent) => e.stopPropagation(),
  onClick: (e: React.MouseEvent) => e.stopPropagation(),
};

interface DealCardProps {
  deal: Deal;
  stageColor: string;
  onClick: () => void;
}

const DealCard = ({ deal, stageColor, onClick }: DealCardProps) => {
  return (
    <Box
      {...useCard(dealItemId(deal))}
      bg="white"
      p={4}
      borderRadius="lg"
      borderWidth="1px"
      borderColor="gray.200"
      boxShadow="sm"
      _hover={{
        boxShadow: 'md',
        borderColor: `${stageColor}.400`,
        transform: 'translateY(-2px)',
      }}
      transition="all 0.2s ease"
      cursor="grab"
      position="relative"
      onClick={onClick}
    >
      <VStack align="stretch" gap={3}>
        {/* Deal Title */}
        <Text
          fontWeight="semibold"
          fontSize="sm"
          color="gray.900"
          lineHeight="1.4"
          css={{
            display: '-webkit-box',
            WebkitLineClamp: 2,
            WebkitBoxOrient: 'vertical',
            overflow: 'hidden'
          }}
        >
          {deal.title}
        </Text>

        {/* Customer */}
        <HStack
          gap={2}
          p={2}
          bg="gray.50"
          borderRadius="md"
        >
          <Box
            p={1.5}
            bg="white"
            borderRadius="md"
            borderWidth="1px"
            borderColor="gray.200"
          >
            <FiUser size={14} color="var(--gray-600)" />
          </Box>
          <Text fontSize="xs" color="gray.700" fontWeight="medium" flex={1}>
            {deal.customer_name || 'No Customer'}
          </Text>
        </HStack>

        {/* Value & Probability Row */}
        <HStack justify="space-between" gap={2}>
          <VStack align="start" gap={0} flex={1}>
            <Text fontSize="xs" color="gray.500" fontWeight="medium">
              Value
            </Text>
            <Text fontSize="lg" fontWeight="bold" color={`${stageColor}.600`}>
              {formatCurrency(Number(deal.value) || 0)}
            </Text>
          </VStack>
          {deal.stage !== 'closed-won' && deal.stage !== 'closed-lost' && (
            <VStack align="end" gap={0}>
              <Text fontSize="xs" color="gray.500" fontWeight="medium">
                Probability
              </Text>
              <Badge 
                colorPalette={
                  deal.probability >= 70 ? 'green' : 
                  deal.probability >= 40 ? 'orange' : 'gray'
                }
                size="sm"
                variant="subtle"
                px={2}
                py={0.5}
              >
                {deal.probability}%
              </Badge>
            </VStack>
          )}
        </HStack>

        {/* Footer Info */}
        <VStack align="stretch" gap={1.5} pt={2} borderTop="1px" borderColor="gray.100">
          <HStack gap={1.5} fontSize="xs" color="gray.500">
            <FiCalendar size={14} />
            <Text>
              {deal.actual_close_date 
                ? `Closed ${formatDate(deal.actual_close_date)}`
                : deal.expected_close_date 
                  ? formatDate(deal.expected_close_date)
                  : 'No date'
              }
            </Text>
          </HStack>
          {deal.assigned_to_name && (
            <HStack gap={1.5} fontSize="xs" color="gray.500">
              <Box
                w={2}
                h={2}
                borderRadius="full"
                bg={`${stageColor}.500`}
              />
              <Text>{deal.assigned_to_name}</Text>
            </HStack>
          )}
        </VStack>
      </VStack>
    </Box>
  );
};

/** What the user can do with a lead. The card only has buttons for what is given. */
interface LeadActions {
  onView?: (lead: Lead) => void;
  onEdit?: (lead: Lead) => void;
  onDelete?: (lead: Lead) => void;
  onMove: (lead: Lead, column: BoardColumn) => Promise<void>;
}

interface LeadCardProps {
  lead: Lead;
  columns: BoardColumn[];
  actions: LeadActions;
}

const LeadCard = ({ lead, columns, actions }: LeadCardProps) => {
  const [movingTo, setMovingTo] = useState<string | null>(null);
  const { onView, onEdit, onDelete, onMove } = actions;
  const currentColumn = findColumn(lead, columns);

  const buttons = [
    { title: 'View Lead', icon: FiEye, color: 'blue', onClick: onView },
    { title: 'Edit Lead', icon: FiEdit, color: 'purple', onClick: onEdit },
    { title: 'Delete Lead', icon: FiTrash2, color: 'red', onClick: onDelete },
  ];

  const handleMove = async (column: BoardColumn) => {
    setMovingTo(column.key);
    await onMove(lead, column);
    setMovingTo(null);
  };

  return (
    <Box
      {...useCard(leadItemId(lead))}
      bg="white"
      p={4}
      borderRadius="lg"
      borderWidth="1px"
      borderColor="blue.200"
      boxShadow="sm"
      _hover={{
        boxShadow: 'md',
        borderColor: 'blue.400',
        transform: 'translateY(-2px)',
      }}
      transition="all 0.2s ease"
      cursor="grab"
      position="relative"
    >
      <VStack align="stretch" gap={3}>
        {/* Header with Badge and Action Buttons */}
        <HStack justify="space-between" align="start">
          <VStack align="start" gap={1} flex={1}>
            <HStack gap={2}>
              <Badge colorPalette="blue" size="sm" w="fit-content">
                Lead
              </Badge>
              <Text fontSize="xs" color="gray.500" fontWeight="medium">
                ID: {lead.id}
              </Text>
            </HStack>
            {lead.stage_name && (
              <Badge
                colorPalette={currentColumn?.color ?? 'gray'}
                size="sm"
                variant="solid"
                w="fit-content"
                fontWeight="bold"
              >
                {lead.stage_name}
              </Badge>
            )}
          </VStack>
          <HStack gap={1} {...notDraggable}>
            {buttons.map(
              ({ title, icon: Icon, color, onClick }) =>
                onClick && (
                  <Button
                    key={title}
                    size="xs"
                    variant="ghost"
                    colorPalette={color}
                    onClick={() => onClick(lead)}
                    title={title}
                  >
                    <Icon size={14} />
                  </Button>
                )
            )}
          </HStack>
        </HStack>

        {/* Lead Name */}
        <Text
          fontWeight="bold"
          fontSize="sm"
          color="gray.900"
          lineHeight="1.4"
          cursor="pointer"
          onClick={() => onView?.(lead)}
        >
          {lead.name || lead.organization_name || 'Unnamed Lead'}
        </Text>

        {/* Contact Info */}
        <HStack
          gap={2}
          p={2}
          bg="gray.50"
          borderRadius="md"
        >
          <Box
            p={1.5}
            bg="white"
            borderRadius="md"
            borderWidth="1px"
            borderColor="gray.200"
          >
            <FiUser size={14} color="var(--gray-600)" />
          </Box>
          <Text fontSize="xs" color="gray.700" fontWeight="medium" flex={1}>
            {lead.email || lead.phone || 'No contact'}
          </Text>
        </HStack>

        {/* Estimated Value */}
        {Number(lead.estimated_value) > 0 && (
          <HStack justify="space-between" gap={2}>
            <VStack align="start" gap={0} flex={1}>
              <Text fontSize="xs" color="gray.500" fontWeight="medium">
                Estimated Value
              </Text>
              <Text fontSize="lg" fontWeight="bold" color="blue.600">
                {formatCurrency(Number(lead.estimated_value))}
              </Text>
            </VStack>
          </HStack>
        )}

        {/* Stage Transition Buttons */}
        <VStack align="stretch" gap={2} pt={2} borderTop="1px" borderColor="gray.100" {...notDraggable}>
          <Text fontSize="xs" color="gray.600" fontWeight="medium">
            Move to:
          </Text>
          <HStack gap={1} flexWrap="wrap">
            {columns
              .filter((column) => column !== currentColumn)
              .map((column) => (
                <Button
                  key={column.key}
                  size="xs"
                  variant="outline"
                  colorPalette={column.color}
                  disabled={movingTo !== null}
                  onClick={() => handleMove(column)}
                  title={`Move to ${column.label}`}
                >
                  {movingTo === column.key ? 'Moving...' : column.label}
                </Button>
              ))}
          </HStack>
        </VStack>

        {/* Footer Info */}
        <VStack align="stretch" gap={1.5} pt={2} borderTop="1px" borderColor="gray.100">
          <HStack gap={1.5} fontSize="xs" color="gray.500">
            <FiCalendar size={14} />
            <Text>
              {lead.created_at ? formatDate(lead.created_at) : 'No date'}
            </Text>
          </HStack>
          {lead.assigned_to_name && (
            <HStack gap={1.5} fontSize="xs" color="gray.500">
              <Box
                w={2}
                h={2}
                borderRadius="full"
                bg="blue.500"
              />
              <Text>{lead.assigned_to_name}</Text>
            </HStack>
          )}
        </VStack>
      </VStack>
    </Box>
  );
};

interface StageColumnProps {
  column: BoardColumn;
  /** All columns of the board, to move leads to. */
  columns: BoardColumn[];
  deals: Deal[];
  leads: Lead[];
  onDealClick: (deal: Deal) => void;
  leadActions: LeadActions;
}

export const StageColumn = ({ column, columns, deals, leads, onDealClick, leadActions }: StageColumnProps) => {
  const { setNodeRef, isOver } = useDroppable({ id: column.key });
  const itemIds = [...deals.map(dealItemId), ...leads.map(leadItemId)];

  return (
    <VStack
      ref={setNodeRef}
      align="stretch"
      bg={isOver ? `${column.color}.50` : 'white'}
      borderRadius="xl"
      borderWidth={isOver ? '2px' : '1px'}
      borderColor={isOver ? `${column.color}.400` : 'gray.200'}
      borderStyle={isOver ? 'dashed' : 'solid'}
      w={{ base: '320px', md: '300px' }}
      minH="600px"
      maxH="calc(100vh - 450px)"
      flexShrink={0}
      boxShadow={isOver ? 'md' : 'sm'}
      transition="all 0.2s ease"
    >
      {/* Stage Header */}
      <Box
        p={4}
        borderBottom="2px solid"
        borderColor={`${column.color}.200`}
        bg={`${column.color}.50`}
        borderTopRadius="xl"
      >
        <HStack justify="space-between" mb={2}>
          <HStack gap={2}>
            <Box
              as={COLUMN_ICONS[column.key]}
              fontSize="md"
              color={`${column.color}.600`}
            />
            <Text fontWeight="bold" fontSize="sm" color="gray.900">
              {column.label}
            </Text>
          </HStack>
          <Badge 
            colorPalette={column.color} 
            size="sm"
            variant="solid"
            px={2}
            py={0.5}
          >
            {itemIds.length}
          </Badge>
        </HStack>
        <Text fontSize="xs" fontWeight="semibold" color={`${column.color}.700`}>
          {formatCurrency(valueOfDeals(deals) + valueOfLeads(leads))}
        </Text>
      </Box>

      {/* Scrollable Items Container */}
      <SortableContext items={itemIds} strategy={verticalListSortingStrategy}>
        <VStack
          align="stretch"
          gap={3}
          p={3}
          flex={1}
          overflowY="auto"
          css={{
            '&::-webkit-scrollbar': {
              width: '6px',
            },
            '&::-webkit-scrollbar-track': {
              background: 'transparent',
            },
            '&::-webkit-scrollbar-thumb': {
              background: '#CBD5E0',
              borderRadius: '10px',
            },
            '&::-webkit-scrollbar-thumb:hover': {
              background: '#A0AEC0',
            },
          }}
        >
          {itemIds.length === 0 && (
            <Box
              textAlign="center"
              py={12}
              px={4}
              borderWidth="2px"
              borderStyle="dashed"
              borderColor="gray.200"
              borderRadius="lg"
              bg="gray.50"
            >
              <Text fontSize="sm" color="gray.400" fontWeight="medium">
                No items
              </Text>
            </Box>
          )}
          {deals.map((deal) => (
            <DealCard key={deal.id} deal={deal} stageColor={column.color} onClick={() => onDealClick(deal)} />
          ))}
          {leads.map((lead) => (
            <LeadCard key={lead.id} lead={lead} columns={columns} actions={leadActions} />
          ))}
        </VStack>
      </SortableContext>
    </VStack>
  );
};

/** What the user sees at the pointer while dragging a deal or lead. */
export const DraggedCard = ({ deal, lead }: { deal?: Deal; lead?: Lead }) => (
  <Box
    bg="white"
    p={4}
    borderRadius="lg"
    borderWidth="2px"
    borderColor={deal ? 'purple.400' : 'blue.400'}
    boxShadow="xl"
    w="300px"
    opacity={0.95}
    transform="rotate(3deg)"
  >
    {deal && (
      <VStack align="stretch" gap={2}>
        <Text fontWeight="semibold" fontSize="sm" color="gray.900">
          {deal.title}
        </Text>
        <HStack gap={2} fontSize="xs" color="gray.600">
          <FiUser size={12} />
          <Text>{deal.customer_name || 'No Customer'}</Text>
        </HStack>
        <Text fontSize="sm" fontWeight="bold" color="purple.600">
          {formatCurrency(Number(deal.value) || 0)}
        </Text>
      </VStack>
    )}
    {lead && (
      <VStack align="stretch" gap={2}>
        <HStack justify="space-between" align="start">
          <Text fontWeight="semibold" fontSize="sm" color="gray.900">
            {lead.name || lead.organization_name || 'Unnamed Lead'}
          </Text>
          <Badge colorPalette="blue" size="sm">
            Lead
          </Badge>
        </HStack>
        {lead.email && (
          <Text fontSize="xs" color="gray.600">
            {lead.email}
          </Text>
        )}
        {Number(lead.estimated_value) > 0 && (
          <Text fontSize="sm" fontWeight="bold" color="blue.600">
            {formatCurrency(Number(lead.estimated_value))}
          </Text>
        )}
      </VStack>
    )}
  </Box>
);

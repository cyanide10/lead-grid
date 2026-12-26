/**
 * State of the sales page: the board with the deals and leads of the active organization,
 * the filters, and what the user can do with the leads and deals
 */
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useProfile } from '@/contexts/ProfileContext';
import { useMoveDealToStage } from '@/features/deals/hooks/useDealMutations';
import { dealService, type DealFilters } from '@/features/deals/services/deal.service';
import { findColumn, getBoardColumns, type BoardColumn } from '@/features/deals/utils/salesBoard';
import { useCreateLead, useDeleteLead, useMoveLeadToStage } from '@/features/leads/hooks/useLeadMutations';
import { useLeads } from '@/features/leads/hooks/useLeads';
import { toaster } from '@/components/ui/toaster';
import type { CreateLeadData, Deal } from '@/types';
import type { Lead } from '@/types/lead.types';
import { cleanFormData, transformLeadFormData } from '@/utils/formTransformers';
import { useOrganizationQuery } from './useOrganizationQuery';
import { usePermissionActions } from './usePermissionActions';

// The most that the server sends at once
const PAGE_SIZE = 100;
// To show what others and the assistant change
const REFETCH_INTERVAL = 10000;

const NO_DEALS: Deal[] = [];
const NO_LEADS: Lead[] = [];

export const dealItemId = (deal: Deal) => `deal-${deal.id}`;
export const leadItemId = (lead: Lead) => `lead-${lead.id}`;

const sumOf = <T,>(items: T[], getValue: (item: T) => string | number | null | undefined) =>
  items.reduce((sum, item) => sum + (Number(getValue(item)) || 0), 0);

export const valueOfDeals = (deals: Deal[]) => sumOf(deals, (deal) => deal.value);
export const valueOfLeads = (leads: Lead[]) => sumOf(leads, (lead) => lead.estimated_value);

export const useSalesPage = () => {
  const navigate = useNavigate();
  const { activeOrganizationId } = useProfile();
  // The permissions for sales are those for orders
  const permissions = usePermissionActions('order');

  const [searchQuery, setSearchQuery] = useState('');
  const [ownerFilter, setOwnerFilter] = useState('all');
  const [stageFilter, setStageFilter] = useState('all');
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);

  const { data: dealsData, isLoading: dealsLoading } = useOrganizationQuery<
    DealFilters,
    Awaited<ReturnType<typeof dealService.getDeals>>
  >(['deals', 'list'], (filters) => dealService.getDeals(filters), { page_size: PAGE_SIZE }, {
    refetchInterval: REFETCH_INTERVAL,
  });
  const { data: leadsData, isLoading: leadsLoading } = useLeads({ page_size: PAGE_SIZE });
  const { data: pipelines, isLoading: pipelinesLoading } = useOrganizationQuery(
    ['pipelines'],
    (filters: { organization?: number }) => dealService.getPipelines(filters)
  );

  const moveDeal = useMoveDealToStage();
  const moveLead = useMoveLeadToStage();
  const createLead = useCreateLead();
  const deleteLead = useDeleteLead();

  const allDeals = dealsData?.results ?? NO_DEALS;
  const allLeads = leadsData?.results ?? NO_LEADS;
  const columns = useMemo(() => {
    const pipeline = pipelines?.find((p) => p.is_default) ?? pipelines?.[0];
    return getBoardColumns(pipeline?.stages ?? []);
  }, [pipelines]);

  const owners = useMemo(() => {
    const names = [...allDeals, ...allLeads].map((item) => item.assigned_to_name);
    return [...new Set(names)].filter((name): name is string => !!name).sort();
  }, [allDeals, allLeads]);

  const { deals, leads } = useMemo(() => {
    const search = searchQuery.toLowerCase();
    const isShown = (item: Deal | Lead, texts: Array<string | null | undefined>) =>
      texts.some((text) => (text ?? '').toLowerCase().includes(search)) &&
      (ownerFilter === 'all' || item.assigned_to_name === ownerFilter) &&
      (stageFilter === 'all' || findColumn(item, columns)?.key === stageFilter);

    return {
      deals: allDeals.filter((deal) => isShown(deal, [deal.title, deal.customer_name])),
      leads: allLeads.filter((lead) => isShown(lead, [lead.name, lead.organization_name, lead.email])),
    };
  }, [allDeals, allLeads, columns, searchQuery, ownerFilter, stageFilter]);

  const board = useMemo(
    () =>
      columns.map((column) => ({
        column,
        deals: deals.filter((deal) => findColumn(deal, columns)?.key === column.key),
        leads: leads.filter((lead) => findColumn(lead, columns)?.key === column.key),
      })),
    [columns, deals, leads]
  );

  const stats = useMemo(() => {
    const wonDeals = deals.filter((deal) => deal.stage === 'closed-won');
    const wonLeads = leads.filter((lead) => lead.stage_name?.toLowerCase().includes('won'));
    const open = deals.filter((deal) => deal.stage !== 'closed-won' && deal.stage !== 'closed-lost').length;
    const won = wonDeals.length;
    return {
      pipelineValue: valueOfDeals(deals) + valueOfLeads(leads),
      open,
      won,
      wonValue: valueOfDeals(wonDeals) + valueOfLeads(wonLeads),
      winRate: won + open > 0 ? Math.round((won / (won + open)) * 100) : 0,
    };
  }, [deals, leads]);

  /** Resolves also when it failed, after telling the user. */
  const moveLeadToColumn = async (lead: Lead, column: BoardColumn): Promise<void> => {
    const stage = { id: column.stageId, key: column.key, name: column.label };
    await moveLead.mutateAsync({ id: lead.id, stage }).catch(() => undefined);
  };

  const moveDealToColumn = (deal: Deal, column: BoardColumn) => {
    if (!column.stageId) {
      toaster.create({
        title: 'Error',
        description: 'Pipeline stage not found. Please ensure you have a pipeline configured.',
        type: 'error',
      });
      return;
    }
    moveDeal.mutate({ id: deal.id, stage: { id: column.stageId, key: column.key, name: column.label } });
  };

  const findItem = (itemId: string) => ({
    deal: deals.find((deal) => dealItemId(deal) === itemId),
    lead: leads.find((lead) => leadItemId(lead) === itemId),
  });

  /**
   * Move a deal or lead to where it was dropped.
   *
   * @param targetId - The key of a column, or the ID of an item in it
   */
  const handleDrop = (itemId: string, targetId: string) => {
    const getColumn = (id: string) => {
      const { deal, lead } = findItem(id);
      const item = deal ?? lead;
      return columns.find((column) => column.key === id) ?? (item && findColumn(item, columns));
    };
    const target = getColumn(targetId);
    if (!target) {
      toaster.create({
        title: 'Drop failed',
        description: 'Could not determine target stage. Please drop the item directly on a stage column.',
        type: 'error',
      });
      return;
    }
    if (target.key === getColumn(itemId)?.key) return;

    const { deal, lead } = findItem(itemId);
    if (deal) moveDealToColumn(deal, target);
    if (lead) moveLeadToColumn(lead, target);
  };

  const handleDeleteLead = (lead: Lead) => {
    const name = lead.name || lead.organization_name || 'this lead';
    if (window.confirm(`Are you sure you want to delete "${name}"? This action cannot be undone.`)) {
      deleteLead.mutate(lead.id);
    }
  };

  const handleCreateLead = (data: CreateLeadData) => {
    const lead = cleanFormData(transformLeadFormData(data, activeOrganizationId || data.organization));
    createLead.mutate(lead as CreateLeadData, { onSuccess: () => setIsCreateDialogOpen(false) });
  };

  return {
    columns,
    board,
    deals,
    leads,
    owners,
    stats,
    permissions,
    isLoading: dealsLoading || leadsLoading || pipelinesLoading,

    searchQuery,
    setSearchQuery,
    ownerFilter,
    setOwnerFilter,
    stageFilter,
    setStageFilter,

    findItem,
    handleDrop,
    moveLeadToColumn,
    handleViewDeal: (deal: Deal) => navigate(`/deals/${deal.id}`),
    handleViewLead: (lead: Lead) => navigate(`/leads/${lead.id}`),
    handleEditLead: (lead: Lead) => navigate(`/leads/${lead.id}/edit`),
    handleDeleteLead,
    createDialogState: {
      isOpen: isCreateDialogOpen,
      isSubmitting: createLead.isPending,
      onOpen: () => setIsCreateDialogOpen(true),
      onClose: () => setIsCreateDialogOpen(false),
      onSubmit: handleCreateLead,
    },
  };
};

/**
 * Mutations for deals. They tell the user how it went and reload the deals.
 *
 * Usage:
 * const createDeal = useCreateDeal();
 * createDeal.mutate({ title: 'Big Deal', customer: 1, value: 50000, ... });
 */
import { useNotifyingMutation } from '@/hooks/useNotifyingMutation';
import { dealService, type DealCreateData } from '../services/deal.service';

const DEAL_QUERIES = [['deals']];

export const useCreateDeal = () =>
  useNotifyingMutation({
    mutationFn: (data: DealCreateData) => dealService.createDeal(data),
    success: (deal) => ({
      title: 'Deal created',
      description: `Deal "${deal.title}" has been created successfully.`,
    }),
    failure: { title: 'Error creating deal', description: 'Failed to create deal. Please try again.' },
    invalidates: DEAL_QUERIES,
  });

export const useUpdateDeal = () =>
  useNotifyingMutation({
    mutationFn: ({ id, data }: { id: number; data: Partial<DealCreateData> }) => dealService.updateDeal(id, data),
    success: (deal) => ({
      title: 'Deal updated',
      description: `Deal "${deal.title}" has been updated successfully.`,
    }),
    failure: { title: 'Error updating deal', description: 'Failed to update deal. Please try again.' },
    invalidates: DEAL_QUERIES,
  });

export const useDeleteDeal = () =>
  useNotifyingMutation({
    mutationFn: (id: number) => dealService.deleteDeal(id),
    success: { title: 'Deal deleted', description: 'Deal has been deleted successfully.' },
    failure: { title: 'Error deleting deal', description: 'Failed to delete deal. Please try again.' },
    invalidates: DEAL_QUERIES,
  });

export const useMoveDealToStage = () =>
  useNotifyingMutation({
    mutationFn: ({ id, stage }: { id: number; stage: { id: number; key: string; name: string } }) =>
      dealService.updateDeal(id, { stage: stage.id }),
    success: (_, { stage }) =>
      stage.key === 'closed-won'
        ? {
            title: 'Deal won!',
            description: 'Deal marked as won. Customer will be created automatically.',
          }
        : { title: 'Deal moved', description: `Deal moved to ${stage.name} stage.` },
    failure: { title: 'Error moving deal', description: 'Failed to move deal.' },
    invalidates: DEAL_QUERIES,
  });

export const useMarkDealWon = () =>
  useNotifyingMutation({
    mutationFn: (id: number) => dealService.markWon(id),
    success: ({ deal }) => ({
      title: 'Deal won! 🎉',
      description: `Congratulations! Deal "${deal.title}" has been won.`,
    }),
    failure: { title: 'Error marking deal as won', description: 'Failed to mark deal as won.' },
    invalidates: DEAL_QUERIES,
  });

export const useMarkDealLost = () =>
  useNotifyingMutation({
    mutationFn: ({ id, reason }: { id: number; reason?: string }) => dealService.markLost(id, { lost_reason: reason }),
    success: ({ deal }) => ({
      title: 'Deal marked as lost',
      description: `Deal "${deal.title}" has been marked as lost.`,
      type: 'info',
    }),
    failure: { title: 'Error marking deal as lost', description: 'Failed to mark deal as lost.' },
    invalidates: DEAL_QUERIES,
  });

export const useReopenDeal = () =>
  useNotifyingMutation({
    mutationFn: (id: number) => dealService.reopen(id),
    success: ({ deal }) => ({
      title: 'Deal reopened',
      description: `Deal "${deal.title}" has been reopened.`,
    }),
    failure: { title: 'Error reopening deal', description: 'Failed to reopen deal.' },
    invalidates: DEAL_QUERIES,
  });

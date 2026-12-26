/**
 * Mutations for leads. They tell the user how it went and reload the leads.
 *
 * Usage:
 * const createLead = useCreateLead();
 * createLead.mutate({ name: 'John Doe', email: 'john@example.com', ... });
 */
import { useNotifyingMutation } from '@/hooks/useNotifyingMutation';
import { leadService } from '../services/lead.service';
import { leadKeys } from './useLeads';
import type { CreateLeadData, UpdateLeadData } from '@/types';
import type { ConvertLeadData, Lead } from '@/types/lead.types';

type LeadId = string | number;

const LEAD_QUERIES = [leadKeys.all];

const nameOf = (lead: Lead) => lead.name || lead.organization_name;

export const useCreateLead = () =>
  useNotifyingMutation({
    mutationFn: (data: CreateLeadData) => leadService.createLead(data),
    success: (lead) => ({
      title: 'Lead created',
      description: `Lead "${nameOf(lead)}" has been created successfully.`,
    }),
    failure: {
      title: 'Error creating lead',
      description: 'Failed to create lead. Please try again.',
      forbidden:
        'You do not have permission to create leads. Please contact your administrator to grant you the "lead:create" permission.',
    },
    invalidates: LEAD_QUERIES,
  });

export const useUpdateLead = () =>
  useNotifyingMutation({
    mutationFn: ({ id, data }: { id: LeadId; data: UpdateLeadData }) => leadService.updateLead(id, data),
    success: (lead) => ({
      title: 'Lead updated',
      description: `Lead "${nameOf(lead)}" has been updated successfully.`,
    }),
    failure: { title: 'Error updating lead', description: 'Failed to update lead. Please try again.' },
    invalidates: LEAD_QUERIES,
  });

export const useDeleteLead = () =>
  useNotifyingMutation({
    mutationFn: (id: LeadId) => leadService.deleteLead(id),
    success: { title: 'Lead deleted', description: 'Lead has been deleted successfully.' },
    failure: { title: 'Error deleting lead', description: 'Failed to delete lead. Please try again.' },
    invalidates: LEAD_QUERIES,
    removes: (id) => [leadKeys.detail(id)],
  });

/** Move a lead to a stage of the pipeline. In the won stage it becomes a customer with a won deal. */
export const useMoveLeadToStage = () =>
  useNotifyingMutation({
    mutationFn: ({ id, stage }: { id: LeadId; stage: { id?: number; key: string; name: string } }) =>
      leadService.moveLeadStage(id, stage),
    success: (_, { stage }) => ({
      title: 'Lead moved',
      description: `Lead moved to ${stage.name} stage.`,
    }),
    failure: { title: 'Error moving lead', description: 'Failed to move lead. Please try again.' },
    invalidates: [...LEAD_QUERIES, ['deals'], ['customers']],
  });

export const useConvertLead = () =>
  useNotifyingMutation({
    mutationFn: ({ id, data }: { id: LeadId; data: ConvertLeadData }) => leadService.convertLead(id, data),
    success: ({ lead }) => ({
      title: 'Lead converted',
      description: `Lead "${nameOf(lead)}" has been converted to a customer.`,
    }),
    failure: { title: 'Error converting lead', description: 'Failed to convert lead.' },
    invalidates: [...LEAD_QUERIES, ['customers']],
  });

export const useConvertLeadToDeal = () =>
  useNotifyingMutation({
    mutationFn: ({ id, stageKey, stageId }: { id: LeadId; stageKey: string; stageId?: number }) =>
      leadService.convertLeadToDeal(id, stageKey, stageId),
    success: ({ lead, message }) => ({
      title: 'Lead converted to deal',
      description: message || `Lead "${nameOf(lead)}" has been converted to a deal.`,
    }),
    failure: { title: 'Error converting lead to deal', description: 'Failed to convert lead to deal.' },
    invalidates: [...LEAD_QUERIES, ['deals'], ['customers']],
  });

export const useQualifyLead = () =>
  useNotifyingMutation({
    mutationFn: (id: LeadId) => leadService.qualifyLead(id),
    success: ({ lead }) => ({
      title: 'Lead qualified',
      description: `Lead "${nameOf(lead)}" has been marked as qualified.`,
    }),
    failure: { title: 'Error qualifying lead', description: 'Failed to qualify lead.' },
    invalidates: LEAD_QUERIES,
  });

export const useDisqualifyLead = () =>
  useNotifyingMutation({
    mutationFn: ({ id, reason }: { id: LeadId; reason?: string }) => leadService.disqualifyLead(id, reason),
    success: ({ lead }) => ({
      title: 'Lead disqualified',
      description: `Lead "${nameOf(lead)}" has been marked as disqualified.`,
    }),
    failure: { title: 'Error disqualifying lead', description: 'Failed to disqualify lead.' },
    invalidates: LEAD_QUERIES,
  });

export const useAssignLead = () =>
  useNotifyingMutation({
    mutationFn: ({ id, employeeId }: { id: LeadId; employeeId: LeadId }) => leadService.assignLead(id, employeeId),
    success: ({ lead }) => ({ title: 'Lead assigned', description: `Lead "${nameOf(lead)}" has been assigned.` }),
    failure: { title: 'Error assigning lead', description: 'Failed to assign lead.' },
    invalidates: LEAD_QUERIES,
  });

export const useUpdateLeadScore = () =>
  useNotifyingMutation({
    mutationFn: ({ id, score, reason }: { id: LeadId; score: number; reason: string }) =>
      leadService.updateLeadScore(id, score, reason),
    success: ({ lead }) => ({
      title: 'Lead score updated',
      description: `Lead score updated to ${lead.lead_score}.`,
    }),
    failure: { title: 'Error updating lead score', description: 'Failed to update lead score.' },
    invalidates: LEAD_QUERIES,
  });

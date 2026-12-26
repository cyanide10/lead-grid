/**
 * Queries and mutations for issues
 */
import { useQuery } from '@tanstack/react-query';
import { useNotifyingMutation } from '@/hooks/useNotifyingMutation';
import { useOrganizationQuery } from '@/hooks/useOrganizationQuery';
import { issueService } from '../services';
import type { ClientRaiseIssueData, CreateIssueData, UpdateIssueData, IssueFilters } from '@/types';

const ISSUES = 'issues';
const ISSUE_QUERIES = [[ISSUES]];

/** Say so if the change was also made in Linear. */
const andSynced = (text: string, isSynced?: boolean) => (isSynced ? `${text} and synced to Linear` : text);

export const useIssues = (filters?: IssueFilters) =>
  useOrganizationQuery<IssueFilters, Awaited<ReturnType<typeof issueService.getAll>>>(
    [ISSUES],
    issueService.getAll,
    filters
  );

export const useIssue = (id: number) =>
  useQuery({
    queryKey: [ISSUES, id],
    queryFn: () => issueService.getById(id),
    enabled: !!id,
  });

export const useIssueComments = (issueId: number) =>
  useQuery({
    queryKey: [ISSUES, issueId, 'comments'],
    queryFn: () => issueService.getComments(issueId),
    enabled: !!issueId,
  });

export const useAddIssueComment = (issueId: number) =>
  useNotifyingMutation({
    mutationFn: (content: string) => issueService.addComment(issueId, content),
    success: ({ synced_to_linear }) => ({
      title: 'Comment Added',
      description: andSynced('Your comment has been added', synced_to_linear),
    }),
    failure: { title: 'Failed to Add Comment', description: 'An error occurred' },
    invalidates: [[ISSUES, issueId, 'comments']],
  });

export const useIssueStats = (filters?: IssueFilters) =>
  useOrganizationQuery([ISSUES, 'stats'], () => issueService.getStats(), filters);

export const useIssueMutations = () => ({
  createIssue: useNotifyingMutation({
    mutationFn: (data: CreateIssueData) => issueService.create(data),
    success: { title: 'Issue Created', description: 'Issue has been logged successfully' },
    failure: { title: 'Error', description: 'Failed to create issue' },
    invalidates: ISSUE_QUERIES,
  }),

  updateIssue: useNotifyingMutation({
    mutationFn: ({ id, data }: { id: number; data: UpdateIssueData }) => issueService.update(id, data),
    success: (issue, { data }) =>
      Object.keys(data).join() === 'status'
        ? {
            title: 'Status Updated',
            description: andSynced(`Issue status changed to ${data.status}`, issue.linear_synced),
          }
        : { title: 'Issue Updated', description: andSynced('Issue has been updated', issue.linear_synced) },
    failure: { title: 'Error', description: 'Failed to update issue' },
    invalidates: ISSUE_QUERIES,
  }),

  deleteIssue: useNotifyingMutation({
    mutationFn: (id: number) => issueService.delete(id),
    success: { title: 'Issue Deleted', description: 'Issue has been deleted successfully' },
    failure: { title: 'Error', description: 'Failed to delete issue' },
    invalidates: ISSUE_QUERIES,
    removes: (id) => [[ISSUES, id]],
  }),

  raiseIssue: useNotifyingMutation({
    mutationFn: (data: CreateIssueData) => issueService.raise(data),
    success: { title: 'Issue Raised', description: 'Issue has been raised successfully' },
    failure: { title: 'Error', description: 'Failed to raise issue' },
    invalidates: ISSUE_QUERIES,
  }),

  resolveIssue: useNotifyingMutation({
    mutationFn: ({ issueId, resolutionNotes }: { issueId: number; resolutionNotes: string }) =>
      issueService.resolve(issueId, resolutionNotes),
    success: { title: 'Issue Resolved', description: 'Issue has been marked as resolved' },
    failure: { title: 'Error', description: 'Failed to resolve issue' },
    invalidates: ISSUE_QUERIES,
  }),

  /** Raise an issue with an organization, as its customer. */
  raiseIssueAsCustomer: useNotifyingMutation({
    mutationFn: (data: ClientRaiseIssueData) => issueService.clientRaise(data),
    success: {
      title: 'Issue Raised',
      description: 'Your issue has been successfully submitted to the organization.',
      duration: 5000,
    },
    failure: { title: 'Error', description: 'Failed to raise issue. Please try again.' },
    invalidates: ISSUE_QUERIES,
  }),

  reopenIssue: useNotifyingMutation({
    mutationFn: (id: number) => issueService.reopen(id),
    success: { title: 'Issue Reopened', description: 'Issue has been reopened', type: 'info' },
    failure: { title: 'Error', description: 'Failed to reopen issue' },
    invalidates: ISSUE_QUERIES,
  }),
});

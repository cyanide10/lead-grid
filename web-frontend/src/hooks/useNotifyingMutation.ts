/**
 * Mutation that tells the user how it went, and loads the data that it changed again
 */
import { useMutation, useQueryClient, type QueryKey } from '@tanstack/react-query';
import { toaster } from '@/components/ui/toaster';
import { getErrorMessage, getErrorStatus } from '@/utils/errorHandling';

interface Notice {
  title: string;
  description: string;
  type?: 'success' | 'info';
  duration?: number;
}

interface NotifyingMutationOptions<TData, TVariables> {
  mutationFn: (variables: TVariables) => Promise<TData>;
  /** What to tell the user when it worked. */
  success: Notice | ((data: TData, variables: TVariables) => Notice);
  /**
   * What to tell the user when it failed. The server's reason, if any, replaces the description,
   * except that `forbidden` replaces the reason if they don't have the permission.
   */
  failure: { title: string; description: string; forbidden?: string };
  /** Queries to load again when it worked, by the start of their key. */
  invalidates: QueryKey[];
  /** Load them again also when it failed, because a part may have worked. */
  invalidatesOnFailure?: boolean;
  /** Queries to forget when it worked, because what they show is gone. */
  removes?: (variables: TVariables) => QueryKey[];
}

export function useNotifyingMutation<TData, TVariables = void>({
  mutationFn,
  success,
  failure,
  invalidates,
  invalidatesOnFailure = false,
  removes,
}: NotifyingMutationOptions<TData, TVariables>) {
  const queryClient = useQueryClient();
  const reload = () => invalidates.forEach((queryKey) => queryClient.invalidateQueries({ queryKey }));

  return useMutation({
    mutationFn,
    onSuccess: (data: TData, variables: TVariables) => {
      const notice = typeof success === 'function' ? success(data, variables) : success;
      toaster.create({ type: 'success', ...notice });

      removes?.(variables).forEach((queryKey) => queryClient.removeQueries({ queryKey }));
      reload();
    },
    onError: (error: Error) => {
      console.error(`${failure.title}:`, error);
      toaster.create({
        title: failure.title,
        description:
          (getErrorStatus(error) === 403 && failure.forbidden) || getErrorMessage(error, failure.description),
        type: 'error',
      });
      if (invalidatesOnFailure) reload();
    },
  });
}

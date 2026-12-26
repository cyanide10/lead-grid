/**
 * React Query's cache. It's kept in localStorage, so that pages show their last data
 * right away after a reload.
 */
import { QueryClient, defaultShouldDehydrateQuery } from '@tanstack/react-query';
import { persistQueryClient } from '@tanstack/react-query-persist-client';
import { createSyncStoragePersister } from '@tanstack/query-sync-storage-persister';

const ONE_DAY = 1000 * 60 * 60 * 24;

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
      gcTime: ONE_DAY,
    },
  },
});

const persister = createSyncStoragePersister({
  storage: window.localStorage,
});

persistQueryClient({
  queryClient,
  persister,
  maxAge: ONE_DAY,
  dehydrateOptions: {
    // Queries with `meta: { persist: false }` always start from the server's answer
    shouldDehydrateQuery: (query) => defaultShouldDehydrateQuery(query) && query.meta?.persist !== false,
  },
});

/**
 * Forget all cached data. Call it when another user or profile takes over: most
 * query keys don't say whose data it is.
 */
export function clearCachedData(): void {
  queryClient.clear();
  persister.removeClient();
}

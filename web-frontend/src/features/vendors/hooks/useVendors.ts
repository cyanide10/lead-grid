/**
 * Queries and mutations for vendors
 */
import { useQuery } from '@tanstack/react-query';
import { useProfile } from '@/contexts/ProfileContext';
import { useNotifyingMutation } from '@/hooks/useNotifyingMutation';
import { useOrganizationQuery } from '@/hooks/useOrganizationQuery';
import { vendorService } from '../services';
import type { CreateVendorData, UpdateVendorData, VendorFilters } from '@/types';

const VENDORS = 'vendors';
const VENDOR_QUERIES = [[VENDORS]];

/**
 * Get the vendors of the active organization
 *
 * @param options.includeOrgFilter - Pass false for the vendors of all organizations, as for a
 *   customer, who is linked to several
 */
export const useVendors = (filters?: VendorFilters, options?: { includeOrgFilter?: boolean }) =>
  useOrganizationQuery<VendorFilters, Awaited<ReturnType<typeof vendorService.getAll>>>(
    [VENDORS],
    vendorService.getAll,
    filters,
    { allOrganizations: options?.includeOrgFilter === false }
  );

export const useVendor = (id: number) =>
  useQuery({
    queryKey: [VENDORS, id],
    queryFn: () => vendorService.getById(id),
    enabled: !!id,
  });

export const useVendorStats = (filters?: VendorFilters) =>
  useOrganizationQuery<VendorFilters, Awaited<ReturnType<typeof vendorService.getStats>>>(
    [VENDORS, 'stats'],
    vendorService.getStats,
    filters
  );

export const useVendorMutations = () => {
  const { activeOrganizationId } = useProfile();

  return {
    createVendor: useNotifyingMutation({
      mutationFn: (data: CreateVendorData) =>
        vendorService.create({ ...data, organization: activeOrganizationId! }),
      success: { title: 'Vendor Created', description: 'Vendor has been created successfully' },
      failure: { title: 'Error', description: 'Failed to create vendor' },
      invalidates: VENDOR_QUERIES,
    }),

    updateVendor: useNotifyingMutation({
      mutationFn: ({ id, data }: { id: number; data: UpdateVendorData }) => vendorService.update(id, data),
      success: { title: 'Vendor Updated', description: 'Vendor has been updated successfully' },
      failure: { title: 'Error', description: 'Failed to update vendor' },
      invalidates: VENDOR_QUERIES,
    }),

    deleteVendor: useNotifyingMutation({
      mutationFn: (id: number) => vendorService.delete(id),
      success: { title: 'Vendor Deleted', description: 'Vendor has been deleted successfully' },
      failure: { title: 'Error', description: 'Failed to delete vendor' },
      invalidates: VENDOR_QUERIES,
    }),

    bulkDeleteVendors: useNotifyingMutation({
      mutationFn: (ids: number[]) => Promise.all(ids.map((id) => vendorService.delete(id))),
      success: { title: 'Vendors Deleted', description: 'Selected vendors have been deleted successfully' },
      failure: { title: 'Error', description: 'Failed to delete vendors' },
      invalidates: VENDOR_QUERIES,
    }),
  };
};

/**
 * Queries and mutations for payments
 */
import { useQuery } from '@tanstack/react-query';
import { useNotifyingMutation } from '@/hooks/useNotifyingMutation';
import { useOrganizationQuery } from '@/hooks/useOrganizationQuery';
import { paymentService } from '../services';
import type { CreatePaymentData, UpdatePaymentData, PaymentFilters } from '@/types';

const PAYMENTS = 'payments';
const PAYMENT_QUERIES = [[PAYMENTS]];

export const usePayments = (filters?: PaymentFilters) =>
  useOrganizationQuery<PaymentFilters, Awaited<ReturnType<typeof paymentService.getAll>>>(
    [PAYMENTS],
    paymentService.getAll,
    filters
  );

export const usePayment = (id: number) =>
  useQuery({
    queryKey: [PAYMENTS, id],
    queryFn: () => paymentService.getById(id),
    enabled: !!id,
  });

export const usePaymentStats = (filters?: PaymentFilters) =>
  useOrganizationQuery([PAYMENTS, 'stats'], () => paymentService.getStats(), filters);

export const usePaymentMutations = () => ({
  createPayment: useNotifyingMutation({
    mutationFn: (data: CreatePaymentData) => paymentService.create(data),
    success: { title: 'Payment Created', description: 'Payment has been created successfully' },
    failure: { title: 'Error', description: 'Failed to create payment' },
    invalidates: PAYMENT_QUERIES,
  }),

  updatePayment: useNotifyingMutation({
    mutationFn: ({ id, data }: { id: number; data: UpdatePaymentData }) => paymentService.update(id, data),
    success: { title: 'Payment Updated', description: 'Payment has been updated successfully' },
    failure: { title: 'Error', description: 'Failed to update payment' },
    invalidates: PAYMENT_QUERIES,
  }),

  deletePayment: useNotifyingMutation({
    mutationFn: (id: number) => paymentService.delete(id),
    success: { title: 'Payment Deleted', description: 'Payment has been deleted successfully' },
    failure: { title: 'Error', description: 'Failed to delete payment' },
    invalidates: PAYMENT_QUERIES,
  }),

  processPayment: useNotifyingMutation({
    mutationFn: (id: number) => paymentService.process(id),
    success: { title: 'Payment Processed', description: 'Payment has been processed successfully' },
    failure: { title: 'Error', description: 'Failed to process payment' },
    invalidates: PAYMENT_QUERIES,
  }),

  markPaymentFailed: useNotifyingMutation({
    mutationFn: (id: number) => paymentService.markFailed(id),
    success: { title: 'Payment Marked as Failed', description: 'Payment status has been updated', type: 'info' },
    failure: { title: 'Error', description: 'Failed to update payment status' },
    invalidates: PAYMENT_QUERIES,
  }),
});

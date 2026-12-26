/**
 * Queries and mutations for orders
 */
import { useQuery } from '@tanstack/react-query';
import { useNotifyingMutation } from '@/hooks/useNotifyingMutation';
import { useOrganizationQuery } from '@/hooks/useOrganizationQuery';
import { orderService } from '../services';
import type { CreateOrderData, UpdateOrderData, OrderFilters } from '@/types';

const ORDERS = 'orders';
const ORDER_QUERIES = [[ORDERS]];

export const useOrders = (filters?: OrderFilters) =>
  useOrganizationQuery<OrderFilters, Awaited<ReturnType<typeof orderService.getAll>>>(
    [ORDERS],
    orderService.getAll,
    filters
  );

export const useOrder = (id: number) =>
  useQuery({
    queryKey: [ORDERS, id],
    queryFn: () => orderService.getById(id),
    enabled: !!id,
  });

export const useOrderStats = (filters?: OrderFilters) =>
  useOrganizationQuery([ORDERS, 'stats'], () => orderService.getStats(), filters);

export const useOrderMutations = () => ({
  createOrder: useNotifyingMutation({
    mutationFn: (data: CreateOrderData) => orderService.create(data),
    success: { title: 'Order Created', description: 'Order has been created successfully' },
    failure: { title: 'Error', description: 'Failed to create order' },
    invalidates: ORDER_QUERIES,
  }),

  updateOrder: useNotifyingMutation({
    mutationFn: ({ id, data }: { id: number; data: UpdateOrderData }) => orderService.update(id, data),
    success: { title: 'Order Updated', description: 'Order has been updated successfully' },
    failure: { title: 'Error', description: 'Failed to update order' },
    invalidates: ORDER_QUERIES,
  }),

  deleteOrder: useNotifyingMutation({
    mutationFn: (id: number) => orderService.delete(id),
    success: { title: 'Order Deleted', description: 'Order has been deleted successfully' },
    failure: { title: 'Error', description: 'Failed to delete order' },
    invalidates: ORDER_QUERIES,
  }),

  completeOrder: useNotifyingMutation({
    mutationFn: (id: number) => orderService.complete(id),
    success: { title: 'Order Completed', description: 'Order has been marked as completed' },
    failure: { title: 'Error', description: 'Failed to complete order' },
    invalidates: ORDER_QUERIES,
  }),

  cancelOrder: useNotifyingMutation({
    mutationFn: (id: number) => orderService.cancel(id),
    success: { title: 'Order Cancelled', description: 'Order has been cancelled', type: 'info' },
    failure: { title: 'Error', description: 'Failed to cancel order' },
    invalidates: ORDER_QUERIES,
  }),
});

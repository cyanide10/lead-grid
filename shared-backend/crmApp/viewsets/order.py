"""
Order related viewsets
"""

from django.db.models import Sum
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from crmApp.models import Order
from crmApp.serializers import OrderListSerializer, OrderSerializer, OrderWriteSerializer
from crmApp.utils.queries import count_by
from crmApp.viewsets.mixins import ActionSerializerMixin, CustomerRecordMixin


class OrderViewSet(ActionSerializerMixin, CustomerRecordMixin, viewsets.ModelViewSet):
    """ViewSet for Order model"""
    resource = 'order'
    queryset = Order.objects.select_related(
        'vendor', 'customer', 'assigned_to', 'created_by'
    ).prefetch_related('items')
    serializer_class = OrderSerializer
    serializer_classes = {
        'list': OrderListSerializer,
        'create': OrderWriteSerializer,
        'update': OrderWriteSerializer,
    }
    filterset_fields = ['organization', 'vendor', 'customer', 'order_type', 'status', 'assigned_to']
    search_fields = ['order_number', 'title', 'description']
    ordering_fields = ['created_at', 'updated_at', 'order_date', 'total_amount']
    ordering = ['-created_at']
    
    @action(detail=True, methods=['post'])
    def complete(self, request, pk=None):
        """Mark order as completed"""
        return self._set_status('completed')
    
    @action(detail=True, methods=['post'])
    def cancel(self, request, pk=None):
        """Cancel an order"""
        return self._set_status('cancelled')
    
    def _set_status(self, status):
        order = self.get_object()
        order.status = status
        order.save()
        return Response(self.get_serializer(order).data)
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get order statistics"""
        queryset = self.get_queryset()
        return Response({
            'total': queryset.count(),
            'total_revenue': queryset.aggregate(total=Sum('total_amount'))['total'] or 0,
            'by_status': count_by(queryset, 'status'),
            'by_type': count_by(queryset, 'order_type')
        })

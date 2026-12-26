"""
Payment related viewsets
"""

from django.db.models import Sum
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from crmApp.models import Employee, Payment
from crmApp.serializers import PaymentListSerializer, PaymentSerializer, PaymentWriteSerializer
from crmApp.utils.queries import count_by, sum_by
from crmApp.viewsets.mixins import ActionSerializerMixin, CustomerRecordMixin


class PaymentViewSet(ActionSerializerMixin, CustomerRecordMixin, viewsets.ModelViewSet):
    """ViewSet for Payment model"""
    resource = 'payment'
    queryset = Payment.objects.select_related('vendor', 'customer', 'order', 'processed_by', 'created_by')
    serializer_class = PaymentSerializer
    serializer_classes = {
        'list': PaymentListSerializer,
        'create': PaymentWriteSerializer,
        'update': PaymentWriteSerializer,
    }
    filterset_fields = ['organization', 'vendor', 'customer', 'order', 'payment_type', 'payment_method', 'status']
    search_fields = ['payment_number', 'invoice_number', 'reference_number', 'transaction_id']
    ordering_fields = ['created_at', 'updated_at', 'payment_date', 'amount']
    ordering = ['-created_at']
    
    @action(detail=True, methods=['post'])
    def process(self, request, pk=None):
        """Mark payment as completed"""
        payment = self.get_object()
        payment.status = 'completed'
        # None for a vendor who isn't an employee of their own organization
        payment.processed_by = Employee.objects.filter(
            user=request.user,
            organization=payment.organization
        ).first()
        payment.save()  # Also sets processed_at
        return Response(self.get_serializer(payment).data)
    
    @action(detail=True, methods=['post'])
    def mark_failed(self, request, pk=None):
        """Mark payment as failed"""
        payment = self.get_object()
        payment.status = 'failed'
        payment.save()
        return Response(self.get_serializer(payment).data)
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get payment statistics"""
        queryset = self.get_queryset()
        return Response({
            'total': queryset.count(),
            'total_amount': queryset.aggregate(total=Sum('amount'))['total'] or 0,
            'by_status': count_by(queryset, 'status'),
            'by_payment_type': sum_by(queryset, 'payment_type', 'amount'),
            'by_payment_method': count_by(queryset, 'payment_method')
        })

"""
Payment related serializers
"""

from rest_framework import serializers
from crmApp.models import Payment
from .vendor import VendorListSerializer
from .customer import CustomerListSerializer
from .employee import EmployeeListSerializer
from .mixins import FullAnswerMixin, SameOrganizationMixin


class PaymentListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for payment lists"""
    vendor_name = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    order_number = serializers.SerializerMethodField()
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    payment_type_display = serializers.CharField(source='get_payment_type_display', read_only=True)
    
    class Meta:
        model = Payment
        fields = [
            'id', 'code', 'payment_number', 'invoice_number',
            'vendor', 'vendor_name', 'customer', 'customer_name',
            'order', 'order_number', 'payment_type', 'payment_type_display',
            'payment_method', 'payment_method_display',
            'amount', 'currency', 'payment_date', 'due_date',
            'status', 'status_display', 'created_at', 'updated_at'
        ]
    
    def get_vendor_name(self, obj):
        return obj.vendor.name if obj.vendor else None
    
    def get_customer_name(self, obj):
        return obj.customer.name if obj.customer else None
    
    def get_order_number(self, obj):
        return obj.order.order_number if obj.order else None


class PaymentSerializer(serializers.ModelSerializer):
    """Full payment serializer"""
    vendor = VendorListSerializer(read_only=True)
    customer = CustomerListSerializer(read_only=True)
    processed_by = EmployeeListSerializer(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    payment_type_display = serializers.CharField(source='get_payment_type_display', read_only=True)
    
    class Meta:
        model = Payment
        fields = [
            'id', 'organization', 'code', 'payment_number',
            'invoice_number', 'reference_number',
            'vendor', 'customer', 'order',
            'payment_type', 'payment_type_display',
            'payment_method', 'payment_method_display',
            'amount', 'currency', 'payment_date', 'due_date',
            'status', 'status_display',
            'transaction_id', 'processed_at', 'processed_by',
            'notes', 'created_by', 'created_at', 'updated_at'
        ]


class PaymentWriteSerializer(SameOrganizationMixin, FullAnswerMixin, serializers.ModelSerializer):
    """Serializer for creating and updating payments"""
    answer_serializer = PaymentSerializer
    
    class Meta:
        model = Payment
        fields = [
            'invoice_number', 'reference_number',
            'vendor', 'customer', 'order',
            'payment_type', 'payment_method',
            'amount', 'currency', 'payment_date', 'due_date',
            'status', 'transaction_id', 'notes'
        ]

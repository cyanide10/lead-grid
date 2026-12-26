"""
Order related serializers
"""

from django.db import transaction
from rest_framework import serializers
from crmApp.models import Order, OrderItem
from .vendor import VendorListSerializer
from .customer import CustomerListSerializer
from .employee import EmployeeListSerializer
from .mixins import FullAnswerMixin, SameOrganizationMixin


class OrderItemSerializer(serializers.ModelSerializer):
    """Serializer for order items"""
    
    class Meta:
        model = OrderItem
        fields = [
            'id', 'product_name', 'description', 'sku',
            'quantity', 'unit_price', 'total_price', 'notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
        extra_kwargs = {'total_price': {'required': False}}  # By default quantity * unit_price


class OrderListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for order lists"""
    vendor_name = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    assigned_to_name = serializers.SerializerMethodField()
    order_type_display = serializers.CharField(source='get_order_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    items_count = serializers.SerializerMethodField()
    
    class Meta:
        model = Order
        fields = [
            'id', 'code', 'order_number', 'title',
            'vendor', 'vendor_name', 'customer', 'customer_name',
            'order_type', 'order_type_display', 'status', 'status_display',
            'total_amount', 'currency', 'order_date',
            'expected_delivery', 'actual_delivery',
            'assigned_to', 'assigned_to_name', 'items_count',
            'created_at', 'updated_at'
        ]
    
    def get_vendor_name(self, obj):
        return obj.vendor.name if obj.vendor else None
    
    def get_customer_name(self, obj):
        return obj.customer.name if obj.customer else None
    
    def get_assigned_to_name(self, obj):
        return obj.assigned_to.full_name if obj.assigned_to else None
    
    def get_items_count(self, obj):
        return obj.items.count()


class OrderSerializer(serializers.ModelSerializer):
    """Full order serializer"""
    vendor = VendorListSerializer(read_only=True)
    customer = CustomerListSerializer(read_only=True)
    assigned_to = EmployeeListSerializer(read_only=True)
    items = OrderItemSerializer(many=True, read_only=True)
    order_type_display = serializers.CharField(source='get_order_type_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    
    class Meta:
        model = Order
        fields = [
            'id', 'organization', 'code', 'order_number',
            'title', 'description', 'vendor', 'customer',
            'order_type', 'order_type_display',
            'status', 'status_display',
            'total_amount', 'currency', 'tax_amount', 'discount_amount',
            'order_date', 'expected_delivery', 'actual_delivery',
            'assigned_to', 'notes', 'terms_and_conditions',
            'items', 'created_by', 'created_at', 'updated_at'
        ]


class OrderWriteSerializer(SameOrganizationMixin, FullAnswerMixin, serializers.ModelSerializer):
    """Serializer for creating and updating orders, with their items"""
    answer_serializer = OrderSerializer
    
    items = OrderItemSerializer(many=True, required=False)
    
    class Meta:
        model = Order
        fields = [
            'title', 'description', 'vendor', 'customer',
            'order_type', 'status', 'total_amount', 'currency',
            'tax_amount', 'discount_amount', 'order_date',
            'expected_delivery', 'actual_delivery', 'assigned_to',
            'notes', 'terms_and_conditions', 'items'
        ]
    
    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop('items', [])
        order = super().create(validated_data)
        self._create_items(order, items)
        return order
    
    @transaction.atomic
    def update(self, instance, validated_data):
        """If items are given, they replace the existing ones"""
        items = validated_data.pop('items', None)
        order = super().update(instance, validated_data)
        if items is not None:
            order.items.all().delete()
            self._create_items(order, items)
        return order
    
    def _create_items(self, order, items):
        for item in items:
            OrderItem.objects.create(order=order, **item)

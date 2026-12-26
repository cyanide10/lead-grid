from rest_framework import serializers
from crmApp.models import Call, Customer


class CallSerializer(serializers.ModelSerializer):
    """Serializer for Call model."""
    
    customer_name = serializers.CharField(source='customer.name', read_only=True)
    initiated_by_name = serializers.CharField(source='initiated_by.full_name', read_only=True, allow_null=True)
    duration_formatted = serializers.CharField(read_only=True)
    
    class Meta:
        model = Call
        fields = [
            'id',
            'call_sid',
            'from_number',
            'to_number',
            'direction',
            'status',
            'start_time',
            'end_time',
            'duration',
            'duration_formatted',
            'recording_url',
            'notes',
            'error_message',
            'organization',
            'customer',
            'customer_name',
            'initiated_by',
            'initiated_by_name',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'call_sid',
            'start_time',
            'end_time',
            'duration',
            'duration_formatted',
            'recording_url',
            'error_message',
            'organization',
            'created_at',
            'updated_at',
        ]


class InitiateCallSerializer(serializers.Serializer):
    """Serializer for initiating a call."""
    
    customer_id = serializers.IntegerField(required=True)
    
    def validate_customer_id(self, value):
        """Validate that the customer exists and has a phone number."""
        try:
            customer = Customer.objects.get(id=value)
        except Customer.DoesNotExist as e:
            raise serializers.ValidationError("Customer not found.") from e
        
        if not customer.phone:
            raise serializers.ValidationError("Customer does not have a phone number.")
        
        return value

"""
Mixin for choosing a serializer by action.
"""


class ActionSerializerMixin:
    """
    Lets a viewset use other serializers for some actions than its serializer_class:
    
        serializer_classes = {'list': LeadListSerializer, 'update': LeadUpdateSerializer}
    
    'update' is for PUT and PATCH requests. Goes before ModelViewSet in the list of base classes.
    """
    serializer_classes = {}
    
    def get_serializer_class(self):
        action = 'update' if self.action == 'partial_update' else self.action
        return self.serializer_classes.get(action) or super().get_serializer_class()

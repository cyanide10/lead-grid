"""
Notification ViewSets
"""

from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from crmApp.models import NotificationPreferences
from crmApp.serializers import NotificationPreferencesSerializer


class NotificationPreferencesViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing the current user's notification preferences
    """
    serializer_class = NotificationPreferencesSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        return NotificationPreferences.objects.filter(user=self.request.user)
    
    @action(detail=False, methods=['get', 'put', 'patch'])
    def me(self, request):
        """
        Get or update current user's notification preferences
        GET: Retrieve preferences
        PUT/PATCH: Update preferences
        """
        preferences, _ = NotificationPreferences.objects.get_or_create(user=request.user)
        if request.method == 'GET':
            return Response(self.get_serializer(preferences).data)
        
        serializer = self.get_serializer(preferences, data=request.data, partial=request.method == 'PATCH')
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
    
    def create(self, request, *args, **kwargs):
        if self.get_queryset().exists():
            return Response(
                {'detail': 'Notification preferences already exist for this user.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        return super().create(request, *args, **kwargs)
    
    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

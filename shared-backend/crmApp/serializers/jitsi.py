"""
Serializers for Jitsi call sessions and user presence
"""
from rest_framework import serializers

from crmApp.models import JitsiCallSession, User, UserPresence
from crmApp.services.jitsi_service import jitsi_service


class UserPresenceSerializer(serializers.ModelSerializer):
    """Serializer for user presence/status"""
    
    username = serializers.CharField(source='user.username', read_only=True)
    full_name = serializers.CharField(source='user.full_name', read_only=True)
    is_online = serializers.BooleanField(read_only=True)
    is_available = serializers.BooleanField(read_only=True)
    
    class Meta:
        model = UserPresence
        fields = [
            'user',
            'username',
            'full_name',
            'status',
            'is_online',
            'is_available',
            'last_seen',
            'available_for_calls',
            'status_message',
            'current_call',
        ]
        read_only_fields = ['user', 'last_seen', 'current_call']


class OnlineUserSerializer(serializers.Serializer):
    """Simplified serializer for listing online users, from their UserPresence"""
    
    id = serializers.IntegerField(source='user_id')
    username = serializers.CharField(source='user.username')
    full_name = serializers.CharField(source='user.full_name')
    status = serializers.CharField()
    available_for_calls = serializers.BooleanField()
    status_message = serializers.CharField()
    current_call_id = serializers.IntegerField(allow_null=True)


class JitsiCallSessionSerializer(serializers.ModelSerializer):
    """Serializer for Jitsi call sessions"""
    
    initiator_name = serializers.CharField(source='initiator.full_name', read_only=True, allow_null=True)
    recipient_name = serializers.CharField(source='recipient.full_name', read_only=True, allow_null=True)
    duration_formatted = serializers.CharField(read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    participant_count = serializers.IntegerField(read_only=True)
    jitsi_url = serializers.SerializerMethodField()
    
    class Meta:
        model = JitsiCallSession
        fields = [
            'id',
            'session_id',
            'room_name',
            'call_type',
            'status',
            'initiator',
            'initiator_name',
            'recipient',
            'recipient_name',
            'participants',
            'started_at',
            'ended_at',
            'duration_seconds',
            'duration_formatted',
            'is_active',
            'participant_count',
            'organization',
            'recording_url',
            'recording_file',
            'notes',
            'jitsi_server',
            'jitsi_url',
            'created_at',
            'updated_at',
        ]
        read_only_fields = [
            'id',
            'session_id',
            'room_name',
            'started_at',
            'ended_at',
            'duration_seconds',
            'organization',
            'created_at',
            'updated_at',
        ]
    
    def get_jitsi_url(self, obj):
        """Get what the current user needs to join the call"""
        try:
            return jitsi_service.get_video_url(obj, self.context['request'].user)
        except Exception as e:
            # Signing the token fails if the API key is invalid
            return {'room_name': obj.room_name, 'error': str(e)}


class InitiateCallSerializer(serializers.Serializer):
    """Serializer for initiating a call"""
    
    recipient_id = serializers.PrimaryKeyRelatedField(
        source='recipient',
        queryset=User.objects.all(),
        required=False,
        allow_null=True,
        error_messages={'does_not_exist': 'Recipient user not found'}
    )
    call_type = serializers.ChoiceField(choices=['audio', 'video'], default='video')


class UpdateCallStatusSerializer(serializers.Serializer):
    """Serializer for updating call status"""
    
    action = serializers.ChoiceField(choices=['answer', 'reject', 'end'])


class UpdatePresenceSerializer(serializers.Serializer):
    """Serializer for updating user presence"""
    
    status = serializers.ChoiceField(choices=['online', 'busy', 'away', 'offline'])
    available_for_calls = serializers.BooleanField(required=False)
    status_message = serializers.CharField(max_length=100, required=False, allow_blank=True)

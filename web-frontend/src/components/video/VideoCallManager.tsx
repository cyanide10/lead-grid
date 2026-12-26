/**
 * VideoCallManager Component
 * Shows the user's current call, wherever they are in the app
 */
import React, { useCallback, useEffect, useState } from 'react';
import { videoService } from '@/services/video.service';
import { toaster } from '@/components/ui/toaster';
import { useAuth } from '@/hooks/useAuth';
import { useVideoCallWebSocket, type VideoCallEvent } from '@/hooks/useVideoCallWebSocket';
import type { CallStatus, VideoCallSession } from '@/types/video.types';
import VideoCallWindow from './VideoCallWindow';

const HEARTBEAT_INTERVAL = 30 * 1000;
/** How long to show that a call was declined. */
const DECLINED_DURATION = 3000;

const SHOWN_STATUSES: CallStatus[] = ['active', 'pending', 'rejected', 'cancelled'];

/** Add what the event leaves out. */
const toSession = ({ data }: VideoCallEvent): VideoCallSession => ({
  ...data,
  session_id: data.room_name,
  jitsi_server: data.jitsi_url?.server_domain || '8x8.vc',
  created_at: data.created_at || '',
  updated_at: data.created_at || '',
  duration_formatted: '',
  organization: 0,
  is_active: data.status === 'active',
  participant_count: data.participants.length,
  recording_url: null,
  notes: '',
});

const notifyCallEnded = () =>
  toaster.create({ title: 'Call Ended', description: 'The call has ended.', type: 'info', duration: 3000 });

const notifyFailure = (description: string) =>
  toaster.create({ title: 'Error', description, type: 'error', duration: 5000 });

const VideoCallManager: React.FC = () => {
  const { isAuthenticated, user } = useAuth();
  const [currentCall, setCurrentCall] = useState<VideoCallSession | null>(null);
  const userId = isAuthenticated ? user?.id ?? null : null;

  const showDeclined = (call: VideoCallSession) => {
    setCurrentCall(call);
    // Unless another call has come in by then
    setTimeout(() => setCurrentCall((shown) => (shown?.id === call.id ? null : shown)), DECLINED_DURATION);
  };

  useVideoCallWebSocket(userId, {
    'call-initiated': (event) => {
      const call = toSession(event);
      setCurrentCall(call);
      if (call.status === 'pending' && call.recipient === userId) {
        toaster.create({
          title: 'Incoming Call',
          description: `${call.initiator_name || 'Someone'} is calling you`,
          type: 'info',
          duration: 10000,
        });
      }
    },
    'call-answered': (event) => setCurrentCall(toSession(event)),
    'call-rejected': (event) => {
      const call = toSession(event);
      showDeclined(call);
      if (call.initiator === userId) {
        toaster.create({
          title: 'Call Declined',
          description: `${call.recipient_name || 'User'} declined your call`,
          type: 'warning',
          duration: 5000,
        });
      }
    },
    'call-ended': () => {
      setCurrentCall(null);
      notifyCallEnded();
    },
  });

  // Show a call that was already going on, or coming in, when the app was opened
  useEffect(() => {
    if (!userId) return;
    videoService
      .getMyActiveCall()
      .then((call) => call && setCurrentCall(call))
      .catch((error) => console.error('Failed to check for a current call:', error));
  }, [userId]);

  // Stay online for the others
  useEffect(() => {
    if (!userId) return;
    const sendHeartbeat = () =>
      videoService.sendHeartbeat().catch((error) => console.error('Failed to send heartbeat:', error));
    sendHeartbeat();
    const timer = setInterval(sendHeartbeat, HEARTBEAT_INTERVAL);
    return () => clearInterval(timer);
  }, [userId]);

  const handleAnswer = useCallback(async (callId: number) => {
    try {
      setCurrentCall(await videoService.answerCall(callId));
    } catch (error) {
      console.error('Failed to answer call:', error);
      notifyFailure('Failed to answer call. Please try again.');
    }
  }, []);

  const handleReject = useCallback(async (callId: number) => {
    try {
      showDeclined(await videoService.rejectCall(callId));
    } catch (error) {
      console.error('Failed to reject call:', error);
      notifyFailure('Failed to decline call.');
    }
  }, []);

  const handleEnd = useCallback(async (callId: number) => {
    setCurrentCall(null); // Close the window right away
    try {
      await videoService.endCall(callId);
    } catch (error) {
      console.error('Failed to end call:', error);
      notifyFailure('Failed to end call in backend.');
    }
  }, []);

  if (!currentCall || !SHOWN_STATUSES.includes(currentCall.status)) {
    return null;
  }
  return (
    <VideoCallWindow
      callSession={currentCall}
      onAnswer={handleAnswer}
      onReject={handleReject}
      onEnd={handleEnd}
      currentUserId={user?.id}
    />
  );
};

export default VideoCallManager;

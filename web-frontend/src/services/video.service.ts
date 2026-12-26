/**
 * Video Service
 * Calls between users, with 8x8 Video (Jitsi)
 */
import apiClient from '@/lib/apiClient';
import type { CallType, OnlineUser, UpdateCallAction, VideoCallResponse, VideoCallSession } from '@/types/video.types';

const CALLS_URL = '/api/jitsi-calls';
const PRESENCE_URL = '/api/user-presence';

const updateStatus = async (callId: number, action: UpdateCallAction): Promise<VideoCallSession> => {
  const response = await apiClient.post<VideoCallResponse>(`${CALLS_URL}/${callId}/update_status/`, { action });
  return response.call_session;
};

export const videoService = {
  /**
   * Call a user. The answer has the token with which to join the call.
   */
  async initiateCall(recipientId: number, callType: CallType = 'video'): Promise<VideoCallSession> {
    const response = await apiClient.post<VideoCallResponse>(`${CALLS_URL}/initiate_call/`, {
      recipient_id: recipientId,
      call_type: callType,
    });
    return response.call_session;
  },

  async initiateCallByEmail(email: string, callType: CallType = 'video'): Promise<VideoCallSession> {
    const response = await apiClient.post<VideoCallResponse>(`${CALLS_URL}/initiate_call_by_email/`, {
      recipient_email: email,
      call_type: callType,
    });
    return response.call_session;
  },

  answerCall: (callId: number) => updateStatus(callId, 'answer'),
  rejectCall: (callId: number) => updateStatus(callId, 'reject'),
  endCall: (callId: number) => updateStatus(callId, 'end'),

  /**
   * Get the call that the user is in, or that is waiting for their answer
   */
  async getMyActiveCall(): Promise<VideoCallSession | null> {
    // Without a call, the answer is empty
    return (await apiClient.get<VideoCallSession | ''>(`${CALLS_URL}/my_active_call/`)) || null;
  },

  /**
   * Get past and current calls, latest first
   */
  getCallHistory(filters?: { status?: string; my_calls?: boolean }): Promise<VideoCallSession[]> {
    return apiClient.get<VideoCallSession[]>(`${CALLS_URL}/`, { params: filters });
  },

  /**
   * Tell the server that the user is online
   */
  async sendHeartbeat(): Promise<void> {
    await apiClient.post(`${PRESENCE_URL}/heartbeat/`);
  },

  getOnlineUsers(): Promise<OnlineUser[]> {
    return apiClient.get<OnlineUser[]>(`${PRESENCE_URL}/online_users/`);
  },
};

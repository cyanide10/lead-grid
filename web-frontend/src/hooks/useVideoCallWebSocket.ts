/**
 * What happens to the user's calls, live from the server through a WebSocket
 */
import { useEffect, useRef } from 'react';
import { API_CONFIG } from '@/config/api.config';
import { session } from '@/lib/session';
import type { CallStatus, CallType, VideoUrlData } from '@/types/video.types';

export interface VideoCallEvent {
  event: 'call-initiated' | 'call-answered' | 'call-rejected' | 'call-ended';
  data: {
    id: number;
    room_name: string;
    call_type: CallType;
    status: CallStatus;
    initiator: number;
    initiator_name: string;
    recipient: number | null;
    recipient_name: string | null;
    jitsi_url: VideoUrlData;
    created_at: string | null;
    started_at: string | null;
    ended_at: string | null;
    duration_seconds: number | null;
    participants: number[];
  };
}

type VideoCallHandlers = Record<VideoCallEvent['event'], (event: VideoCallEvent) => void>;

const WS_BASE_URL =
  import.meta.env.VITE_WS_BASE_URL || API_CONFIG.BASE_URL.replace(/^http/, 'ws') || 'ws://localhost:8000';
const RECONNECT_DELAY = 3000;
const PING_INTERVAL = 30000;

/**
 * Listen to the calls of this user, and reconnect whenever the connection is lost.
 *
 * @param userId - Nobody's calls if null
 */
export const useVideoCallWebSocket = (userId: number | null, handlers: VideoCallHandlers): void => {
  const latestHandlers = useRef(handlers);
  useEffect(() => {
    latestHandlers.current = handlers;
  });

  useEffect(() => {
    if (!userId) return;

    let socket: WebSocket;
    let pingTimer: ReturnType<typeof setInterval> | undefined;
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined;
    let isStopped = false;

    const connect = () => {
      // Browsers can't send a header with a WebSocket, so the token goes in as a subprotocol
      socket = new WebSocket(`${WS_BASE_URL}/ws/video-call/${userId}/`, ['bearer', session.getToken()]);

      socket.onopen = () => {
        pingTimer = setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: 'ping', timestamp: Date.now() }));
          }
        }, PING_INTERVAL);
      };

      // Other messages are the answers to connecting and to pings
      socket.onmessage = ({ data }) => {
        try {
          const message = JSON.parse(data);
          latestHandlers.current[message.event as VideoCallEvent['event']]?.(message);
        } catch (error) {
          console.error('Failed to handle a call event:', error);
        }
      };

      socket.onclose = () => {
        clearInterval(pingTimer);
        if (!isStopped) {
          reconnectTimer = setTimeout(connect, RECONNECT_DELAY);
        }
      };
    };
    connect();

    return () => {
      isStopped = true;
      clearTimeout(reconnectTimer);
      clearInterval(pingTimer);
      socket.close();
    };
  }, [userId]);
};

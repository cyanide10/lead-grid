/**
 * Live events that the server sends to the signed-in user, through Pusher
 */
import { useEffect, useRef } from 'react';
import Pusher from 'pusher-js';
import { API_CONFIG } from '@/config/api.config';
import { session } from '@/lib/session';
import { useAuth } from './useAuth';

const PUSHER_KEY = import.meta.env.VITE_PUSHER_KEY || '5ea9fef4e6e142b94ac4';
const PUSHER_CLUSTER = import.meta.env.VITE_PUSHER_CLUSTER || 'ap2';

let pusher: Pusher | null = null;

function getPusher(): Pusher {
  if (!pusher) {
    pusher = new Pusher(PUSHER_KEY, {
      cluster: PUSHER_CLUSTER,
      enabledTransports: ['ws', 'wss'],
      forceTLS: true,
      channelAuthorization: {
        transport: 'ajax',
        endpoint: `${API_CONFIG.BASE_URL}/api/pusher/auth/`,
        // Asked for every time, because the token is renewed now and then
        headersProvider: () => ({ Authorization: session.getAuthorization() ?? '' }),
      },
    });
    pusher.connection.bind('error', (error: unknown) => console.error('Pusher connection error:', error));
  }
  return pusher;
}

// Many components listen on the same channel. It's left when the last one is gone.
const listeners = new Map<string, number>();

function joinChannel(name: string) {
  listeners.set(name, (listeners.get(name) ?? 0) + 1);
  return getPusher().subscribe(name);
}

function leaveChannel(name: string) {
  const remaining = (listeners.get(name) ?? 1) - 1;
  if (remaining > 0) {
    listeners.set(name, remaining);
  } else {
    listeners.delete(name);
    getPusher().unsubscribe(name);
  }
}

/**
 * Call back whenever the server sends the user this event
 */
export const useUserEvent = <TData = unknown>(eventName: string, callback: (data: TData) => void): void => {
  const { user } = useAuth();
  const userId = user?.id;

  const latestCallback = useRef(callback);
  useEffect(() => {
    latestCallback.current = callback;
  });

  useEffect(() => {
    if (!userId) return;

    const channelName = `private-user-${userId}`;
    const handleEvent = (data: TData) => latestCallback.current(data);
    const channel = joinChannel(channelName);
    channel.bind(eventName, handleEvent);

    return () => {
      channel.unbind(eventName, handleEvent);
      leaveChannel(channelName);
    };
  }, [userId, eventName]);
};

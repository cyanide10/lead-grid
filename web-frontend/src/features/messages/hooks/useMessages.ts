/**
 * Messages between users. New ones arrive through Pusher, and by asking again every few seconds.
 */
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import api from '@/lib/apiClient';
import { useAuth } from '@/hooks/useAuth';
import { useUserEvent } from '@/hooks/usePusher';

/** Stands for the AI assistant where a user id is expected. */
export const AI_ASSISTANT_ID = -1;

interface MessageUser {
  id: number;
  email: string;
  first_name?: string;
  last_name?: string;
}

export interface Message {
  id: number;
  sender: MessageUser;
  recipient: MessageUser;
  content: string;
  subject?: string;
  is_read: boolean;
  read_at?: string;
  created_at: string;
  organization?: number;
  related_lead?: number;
  related_deal?: number;
  related_customer?: number;
  attachments?: any[];
}

export interface Conversation {
  id: number;
  participant1: any;
  participant2: any;
  other_participant: any;
  last_message?: Message;
  last_message_at?: string;
  unread_count: number;
  organization?: number;
}

export interface SendMessageData {
  recipient_id: number;
  content: string;
  subject?: string;
  related_lead_id?: number;
  related_deal_id?: number;
  related_customer_id?: number;
  attachments?: any[];
}

/** What Pusher sends with `new-message`. */
interface NewMessageEvent {
  message?: {
    id: number;
    content: string;
    subject?: string | null;
    sender_id: number;
    recipient_id: number;
    is_read?: boolean;
    created_at: string;
    organization_id?: number;
  };
  sender?: MessageUser;
}

const messageKeys = {
  all: ['messages'],
  withUser: (userId: number | null) => ['messages', 'with-user', userId],
  conversations: ['conversations'],
  unreadCount: ['message-unread-count'],
};

// Pusher and refetchInterval keep these up to date while they are shown
const LIVE_QUERY_OPTIONS = {
  retry: 2,
  gcTime: Infinity,
  refetchOnReconnect: false,
  refetchOnWindowFocus: false,
} as const;

export const useSendMessage = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: SendMessageData) => api.post<Message>('/api/messages/send/', data),
    onSuccess: async (_message, { recipient_id }) => {
      await queryClient.refetchQueries({ queryKey: messageKeys.withUser(recipient_id), exact: true });
      await queryClient.refetchQueries({ queryKey: messageKeys.conversations });
      queryClient.invalidateQueries({ queryKey: messageKeys.unreadCount });
    },
  });
};

/** The users to whom the user may write. */
export const useRecipients = () =>
  useQuery({
    queryKey: ['message-recipients'],
    queryFn: () => api.get<MessageUser[]>('/api/messages/recipients/'),
  });

export const useConversations = () => {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  const reload = () => {
    queryClient.invalidateQueries({ queryKey: messageKeys.conversations });
    queryClient.invalidateQueries({ queryKey: messageKeys.unreadCount });
  };
  useUserEvent('new-message', reload);
  useUserEvent('conversation-updated', reload);

  return useQuery({
    ...LIVE_QUERY_OPTIONS,
    queryKey: messageKeys.conversations,
    queryFn: async () => {
      const response = await api.get<Conversation[] | { results: Conversation[] }>('/api/conversations/');
      return Array.isArray(response) ? response : response.results;
    },
    enabled: !!user,
    staleTime: 10000,
    refetchInterval: 10000,
  });
};

/**
 * The messages between the user and another one, oldest first. None without a userId.
 */
export const useMessagesWithUser = (userId: number | null) => {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  useUserEvent<NewMessageEvent>('new-message', ({ message, sender }) => {
    const isInThisConversation =
      message &&
      ((message.sender_id === userId && message.recipient_id === user?.id) ||
        (message.sender_id === user?.id && message.recipient_id === userId));
    if (!isInThisConversation) return;

    // Show it right away. The next refetch adds what the event leaves out.
    queryClient.setQueryData<Message[]>(messageKeys.withUser(userId), (messages = []) =>
      messages.some(({ id }) => id === message.id)
        ? messages
        : [
            ...messages,
            {
              id: message.id,
              sender: sender ?? { id: message.sender_id, email: '' },
              recipient: { id: message.recipient_id, email: '' },
              content: message.content,
              subject: message.subject ?? undefined,
              is_read: message.is_read ?? false,
              created_at: message.created_at,
              organization: message.organization_id,
            },
          ]
    );
  });

  return useQuery({
    ...LIVE_QUERY_OPTIONS,
    queryKey: messageKeys.withUser(userId),
    queryFn: () => api.get<Message[]>('/api/messages/with_user/', { params: { user_id: userId } }),
    enabled: !!userId && userId !== AI_ASSISTANT_ID,
    staleTime: 5000,
    refetchInterval: 5000,
  });
};

export const useUnreadCount = () => {
  const { user } = useAuth();
  const queryClient = useQueryClient();

  useUserEvent('unread-count-updated', () => {
    queryClient.invalidateQueries({ queryKey: messageKeys.unreadCount });
  });

  return useQuery({
    queryKey: messageKeys.unreadCount,
    queryFn: async () => {
      const response = await api.get<{ unread_count: number }>('/api/messages/unread_count/');
      return response.unread_count;
    },
    enabled: !!user,
    refetchInterval: 30000, // In case an event got lost
  });
};

export const useMarkMessageRead = () => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (messageId: number) => api.post(`/api/messages/${messageId}/mark_read/`),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: messageKeys.all });
      queryClient.invalidateQueries({ queryKey: messageKeys.conversations });
      queryClient.invalidateQueries({ queryKey: messageKeys.unreadCount });
    },
  });
};

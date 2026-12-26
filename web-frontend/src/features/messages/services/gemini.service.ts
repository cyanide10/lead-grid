/**
 * Gemini AI Service
 * Talks to the AI assistant on the server
 */
import api, { fetchWithAuth } from '@/lib/apiClient';
import type {
  GeminiChatRequest,
  GeminiSavedConversation,
  GeminiStatusResponse,
  GeminiStreamEvent,
} from '@/types/gemini.types';

const BASE_URL = '/api/gemini';

/** Read the `data: {…}` lines of server-sent events. */
async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<GeminiStreamEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let unfinishedLine = '';

  try {
    while (true) {
      const { done, value } = await reader.read();
      const lines = (unfinishedLine + (done ? decoder.decode() : decoder.decode(value, { stream: true }))).split('\n');
      unfinishedLine = done ? '' : lines.pop()!;

      for (const line of lines) {
        const json = line.startsWith('data: ') ? line.slice(6).trim() : '';
        if (!json) continue;
        try {
          yield JSON.parse(json) as GeminiStreamEvent;
        } catch (error) {
          if (!(error instanceof SyntaxError)) throw error;
          console.error('Invalid event from the assistant:', line);
        }
      }
      if (done) return;
    }
  } finally {
    reader.releaseLock();
  }
}

export const geminiService = {
  async checkStatus(): Promise<GeminiStatusResponse> {
    try {
      return await api.get<GeminiStatusResponse>(`${BASE_URL}/status/`);
    } catch (error) {
      console.error('Failed to check Gemini status:', error);
      throw new Error('Failed to connect to Gemini service. Please ensure the backend server is running.');
    }
  },

  /**
   * Send a message and get the answer piece by piece
   */
  async *streamChat(request: GeminiChatRequest): AsyncGenerator<GeminiStreamEvent> {
    let response: Response;
    try {
      response = await fetchWithAuth(`${BASE_URL}/chat/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(request),
      });
    } catch (error) {
      if (error instanceof TypeError) {
        throw new Error('Failed to connect to backend server. Please ensure the server is running.');
      }
      throw error;
    }

    if (response.status === 401) {
      throw new Error('Not authenticated. Please log in to use the AI assistant.');
    }
    if (!response.ok) {
      const errorText = await response.text().catch(() => 'Unknown error');
      throw new Error(`HTTP error! status: ${response.status}, message: ${errorText}`);
    }
    if (!response.body) {
      throw new Error('No response body');
    }
    yield* readEvents(response.body);
  },

  /** Get a saved conversation with its messages. */
  getConversation(conversationId: string): Promise<GeminiSavedConversation> {
    return api.get<GeminiSavedConversation>(`${BASE_URL}/conversations/${conversationId}/`);
  },
};

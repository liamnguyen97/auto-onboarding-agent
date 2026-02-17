/**
 * API Client for communicating with backend
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface ChatMessage {
  thread_id: string;
  message: string;
  file_id?: string;
}

export interface AgentEvent {
  type: 'text' | 'progress' | 'form_field' | 'done' | 'error';
  content?: string;
  current?: number;
  total?: number;
  current_field?: string;
  field_name?: string;
  field_label?: string;
  field_value?: string;
  progress?: string;
  message?: string;
}

/**
 * Upload a file to the backend
 */
export async function uploadFile(file: File): Promise<{ file_id: string; filename: string }> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_BASE_URL}/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    throw new Error(`Upload failed: ${response.statusText}`);
  }

  return response.json();
}

/**
 * Send a chat message and receive SSE stream
 */
export async function* streamChatResponse(
  chatMessage: ChatMessage
): AsyncIterableIterator<AgentEvent> {
  const response = await fetch(`${API_BASE_URL}/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(chatMessage),
  });

  if (!response.ok) {
    throw new Error(`Chat failed: ${response.statusText}`);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error('No response body');
  }

  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();

    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    // Process complete SSE messages
    const lines = buffer.split('\n\n');
    buffer = lines.pop() || ''; // Keep incomplete message in buffer

    for (const line of lines) {
      if (line.startsWith('data: ')) {
        const data = line.slice(6); // Remove "data: " prefix
        try {
          const event = JSON.parse(data) as AgentEvent;
          yield event;

          if (event.type === 'done') {
            return;
          }
        } catch (e) {
          console.error('Failed to parse SSE event:', data, e);
        }
      }
    }
  }
}

/**
 * Get current conversation state
 */
export async function getState(thread_id: string): Promise<any> {
  const response = await fetch(`${API_BASE_URL}/state/${thread_id}`);

  if (!response.ok) {
    throw new Error(`Get state failed: ${response.statusText}`);
  }

  return response.json();
}

/**
 * Clear conversation state
 */
export async function clearState(thread_id: string): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/state/${thread_id}`, {
    method: 'DELETE',
  });

  if (!response.ok) {
    throw new Error(`Clear state failed: ${response.statusText}`);
  }
}

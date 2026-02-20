/**
 * API Client for communicating with backend
 */

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export interface ChatMessage {
  thread_id: string;
  message: string;
  file_id?: string;
}

// AG-UI Protocol event types
export interface RunStartedEvent {
  type: "RUN_STARTED";
  run_id: string;
  thread_id: string;
  timestamp: string;
  metadata?: Record<string, any>;
}

export interface RunFinishedEvent {
  type: "RUN_FINISHED";
  run_id: string;
  thread_id: string;
  timestamp: string;
  metadata?: Record<string, any>;
}

export interface RunErrorEvent {
  type: "RUN_ERROR";
  run_id: string;
  thread_id: string;
  timestamp: string;
  error: string;
  error_type?: string;
  traceback?: string;
  recoverable: boolean;
}

export interface StepStartedEvent {
  type: "STEP_STARTED";
  run_id: string;
  thread_id: string;
  timestamp: string;
  step_id: string;
  step_name: string;
  metadata?: Record<string, any>;
}

export interface StepFinishedEvent {
  type: "STEP_FINISHED";
  run_id: string;
  thread_id: string;
  timestamp: string;
  step_id: string;
  step_name: string;
  metadata?: Record<string, any>;
}

export interface TextMessageContentEvent {
  type: "TEXT_MESSAGE_CONTENT";
  run_id: string;
  thread_id: string;
  timestamp: string;
  message_id?: string;
  content: string;
  role?: "assistant" | "user" | "system";
}

export interface JsonPatchOperation {
  op: "add" | "remove" | "replace" | "move" | "copy" | "test";
  path: string;
  value?: any;
  from?: string;
}

export interface StateDeltaEvent {
  type: "STATE_DELTA";
  run_id: string;
  thread_id: string;
  timestamp: string;
  delta: JsonPatchOperation[];
}

export interface StateSnapshotEvent {
  type: "STATE_SNAPSHOT";
  run_id: string;
  thread_id: string;
  timestamp: string;
  snapshot: Record<string, any>;
}

export interface InterruptEvent {
  type: "INTERRUPT";
  run_id: string;
  thread_id: string;
  timestamp: string;
  interrupt_type: string;
  message: string;
  resumable: boolean;
  context?: Record<string, any>;
}

export interface ToolCallStartEvent {
  type: "TOOL_CALL_START";
  run_id: string;
  thread_id: string;
  timestamp: string;
  tool_call_id: string;
  tool_name: string;
  metadata?: Record<string, any>;
}

export interface ToolCallArgsEvent {
  type: "TOOL_CALL_ARGS";
  run_id: string;
  thread_id: string;
  timestamp: string;
  tool_call_id: string;
  args: Record<string, any>;
}

export interface ToolCallEndEvent {
  type: "TOOL_CALL_END";
  run_id: string;
  thread_id: string;
  timestamp: string;
  tool_call_id: string;
}

export interface ToolResultEvent {
  type: "TOOL_RESULT";
  run_id: string;
  thread_id: string;
  timestamp: string;
  tool_call_id: string;
  result: any;
  error?: string;
}

// Union type for all AG-UI protocol events
export type AgentEvent =
  | RunStartedEvent
  | RunFinishedEvent
  | RunErrorEvent
  | StepStartedEvent
  | StepFinishedEvent
  | TextMessageContentEvent
  | StateDeltaEvent
  | StateSnapshotEvent
  | InterruptEvent
  | ToolCallStartEvent
  | ToolCallArgsEvent
  | ToolCallEndEvent
  | ToolResultEvent;

/**
 * Upload a file to the backend
 */
export async function uploadFile(
  file: File,
): Promise<{ file_id: string; filename: string }> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/upload`, {
    method: "POST",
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
  chatMessage: ChatMessage,
): AsyncIterableIterator<AgentEvent> {
  const response = await fetch(`${API_BASE_URL}/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(chatMessage),
  });

  if (!response.ok) {
    throw new Error(`Chat failed: ${response.statusText}`);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error("No response body");
  }

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();

    if (done) break;

    buffer += decoder.decode(value, { stream: true });

    // Process complete SSE messages
    const lines = buffer.split("\n\n");
    buffer = lines.pop() || ""; // Keep incomplete message in buffer

    for (const line of lines) {
      if (line.startsWith("data: ")) {
        const data = line.slice(6); // Remove "data: " prefix
        try {
          const event = JSON.parse(data) as AgentEvent;
          yield event;

          // Stop on RUN_FINISHED
          if (event.type === "RUN_FINISHED") {
            return;
          }
        } catch (e) {
          console.error("Failed to parse SSE event:", data, e);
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
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error(`Clear state failed: ${response.statusText}`);
  }
}

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AI Onboarding Assistant with multi-turn conversation for collecting employee data. The system detects missing fields in uploaded files and collects them through natural conversation with progressive form filling.

**Key Design**: Event-driven architecture with Server-Sent Events (SSE) for real-time updates using the **AG-UI Protocol** for standardized agent-UI communication. Form fills progressively as data becomes available, not in bulk at the end.

**AG-UI Protocol**: Standardized event vocabulary for agent-UI interactions, providing lifecycle management (RUN/STEP), state synchronization (STATE*SNAPSHOT/STATE_DELTA), tool call visibility (TOOL_CALL*\*), and human-in-the-loop approvals (INTERRUPT). Migration completed in Phase 0-6 with full backward compatibility maintained.

## Architecture

### Backend (FastAPI + Python)

**Dual Agent System**:

- `app/agent.py`: Basic rule-based agent (no API key needed)
- `app/agent_llm.py`: LLM-powered agent using OpenAI GPT-4o-mini
- `app/llm_agent.py`: OpenAI client wrapper for natural language processing
- Switched via `AGENT_MODE` env var (llm/basic)

**State Machine Flow**:

```
initial → collecting → awaiting_confirmation → complete
```

State stored in-memory via `conversation_states` dict (keyed by thread_id). Each state tracks:

- `stage`: Current conversation stage
- `employee_data`: Collected field values
- `missing_fields`: List of fields still needed
- `current_field_index`: Progress through missing fields

**Event System (AG-UI Protocol)**:
Backend yields AG-UI protocol events via async generators. All events include `run_id`, `thread_id`, and `timestamp`:

**Lifecycle Events**:

- `RUN_STARTED` / `RUN_FINISHED`: Overall conversation run lifecycle
- `STEP_STARTED` / `STEP_FINISHED`: Individual step lifecycle (file*parsing, missing_detection, collect_field*\*, form_filling, confirmation)
- `RUN_ERROR` / `STEP_ERROR`: Error handling

**Content Events**:

- `TEXT_MESSAGE_CONTENT`: Chat messages to display
- `STATE_SNAPSHOT`: Initial state with full form structure
- `STATE_DELTA`: Incremental form updates using JSON Patch (RFC 6902)

**Tool Events**:

- `TOOL_CALL_START` / `TOOL_CALL_ARGS` / `TOOL_CALL_END`: Tool execution lifecycle
- `TOOL_RESULT`: Tool execution result

**Human-in-the-Loop**:

- `INTERRUPT`: Approval gates (type: "approval" for form submission, "validation_error" for invalid input)

**Critical Pattern**: Form fields are updated via `STATE_DELTA` events immediately after parsing and after each user input. This creates progressive filling animation using JSON Patch operations.

### Frontend (Next.js + TypeScript)

**Layout**: 70/30 split (form left, chat right) with independent scroll containers.

**SSE Streaming**: `lib/api.ts` provides `streamChatResponse()` async generator that parses SSE events from backend. Frontend consumes this in a for-await loop.

**Form State**: `formFields` object maps field names to `FormFieldData` with:

- `filled`: Boolean flag for animation/styling
- `value`: Current value
- `name` and `label`: Display metadata

**Confirm Flow**: After all fields filled, show Confirm button → POST to `/confirm-onboarding/{thread_id}` → backend submits to mock API → display success message.

## Development Commands

### Backend Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Backend Run

```bash
cd backend
source .venv/bin/activate
uvicorn main:app --reload --port 8000
```

Backend runs on `http://localhost:8000` with auto-reload enabled.

### Frontend Setup

```bash
cd frontend
npm install
```

### Frontend Run

```bash
cd frontend
npm run dev
```

Frontend runs on `http://localhost:3000` (port is locked to avoid CORS issues).

### Environment Configuration

Create `backend/.env`:

```env
OPENAI_API_KEY=sk-...  # Required for LLM mode
AGENT_MODE=llm         # or "basic" for rule-based
```

## Key Files and Patterns

### Field Configuration (`backend/app/models/field_config.py`)

Defines all 9 employee fields with validation rules. Each `FieldConfig` has:

- Validation pattern (regex) or custom validation function
- User-friendly prompts with emojis
- Examples for user guidance
- Required/optional flags

**Pattern**: Parser extracts data → field validation runs → only valid data saved.

### Text Parser (`backend/app/utils/parser.py`)

Pattern-matching parser that extracts employee info from text files. Uses multiple pattern variations per field (e.g., "Full Name:", "Name:", "Họ tên:").

**Critical Bug Fix**: Uses `matched` flag to break inner loop only, not outer loop. Previous version broke outer loop after first match, causing it to stop after first field.

### Agent Event Flow

**When file uploaded**:

1. Parse file → extract available fields
2. Emit `form_field` events for each available field (progressive filling starts immediately)
3. Identify missing fields
4. If all complete → stage = "awaiting_confirmation"
5. If missing fields → stage = "collecting" → ask first question

**When user answers**:

1. Validate answer (LLM or rule-based)
2. If valid → emit `form_field` event → save to state → ask next
3. If invalid → re-ask with error message
4. When all collected → stage = "awaiting_confirmation" → emit `ready_to_submit`

**Form Filling**:

- Silent filling (no "Filling form..." chat messages)
- Only `form_field` events emitted
- Employee ID auto-generated silently if missing
- No auto-submit - requires manual confirmation

### SSE Implementation (`backend/main.py` + `frontend/lib/api.ts`)

Backend streams events via FastAPI's `StreamingResponse`:

```python
async def event_stream():
    async for event in agent.process_message(...):
        event_data = json.dumps(event, ensure_ascii=False)
        yield f"data: {event_data}\n\n"
```

Frontend parses SSE stream with buffering to handle chunked messages:

```typescript
const lines = buffer.split("\n\n");
buffer = lines.pop() || ""; // Keep incomplete in buffer
```

### CORS Configuration

Backend allows all localhost ports via regex: `r"http://localhost:\d+"`. This prevents CORS errors when frontend port changes.

Frontend locked to port 3000 via `package.json` scripts: `"dev": "next dev -p 3000"`.

## Testing

Test files in `test_files/`:

- `complete_employee.txt`: All 9 fields present
- `incomplete_employee.txt`: Missing 2-3 fields
- `minimal_employee.txt`: Only 2-3 fields present

**Manual testing flow**:

1. Start backend and frontend
2. Navigate to `http://localhost:3000/onboarding`
3. Upload test file
4. Watch progressive form filling
5. Answer questions for missing fields
6. Click Confirm button when ready
7. Verify success message with employee ID and confirmation code

## Important Notes

**State Access**: When accessing state in endpoints, use `agent.states[thread_id]` directly (returns `ConversationState` object), not `agent.get_state(thread_id)` (returns dict).

**Stage Checking**: Accept both "awaiting_confirmation" and "complete" stages in `/confirm-onboarding` endpoint for robustness.

**Form Display**: Shows 8 fields (Employee ID hidden from UI but auto-generated in backend).

**Date Format**: DD/MM/YYYY (not MM/DD/YYYY) - Vietnamese format.

**Vietnamese Language**: All user-facing messages in Vietnamese, prompts use emojis for friendliness.

**No Auto-Submit**: User must explicitly click Confirm button. Form completion only enables button, doesn't trigger submission.

## AG-UI Protocol Implementation

### Overview

The application uses the **AG-UI (Agent-UI) Protocol** - a standardized event vocabulary for agent-UI interactions. This provides better observability, debugging, and scalability compared to ad-hoc custom events.

### Event Categories

**1. Run Lifecycle** (3 events):

- `RUN_STARTED`: Run begins, emitted at start of `/chat` request
- `RUN_FINISHED`: Run completes successfully
- `RUN_ERROR`: Run encounters fatal error

**2. Step Lifecycle** (3 events):

- `STEP_STARTED`: Operation begins (file*parsing, missing_detection, collect_field*\*)
- `STEP_FINISHED`: Operation completes with metadata (fields_found, etc.)
- `STEP_ERROR`: Operation fails with error details

**3. Tool Calls** (4 events):

- `TOOL_CALL_START`: Tool execution begins (parse_employee_file, validate_field)
- `TOOL_CALL_ARGS`: Tool arguments logged
- `TOOL_CALL_END`: Tool execution completes
- `TOOL_RESULT`: Tool returns result or error

**4. Messages** (3 events):

- `TEXT_MESSAGE_START`: Message streaming begins
- `TEXT_MESSAGE_CONTENT`: Message content chunk
- `TEXT_MESSAGE_END`: Message streaming ends

**5. State Management** (2 events):

- `STATE_SNAPSHOT`: Complete state broadcast (initial form structure)
- `STATE_DELTA`: Incremental updates via JSON Patch (RFC 6902)

**6. Interrupts** (1 event):

- `INTERRUPT`: Human-in-the-loop gate (approval, validation_error)

### Event Flow Example

```
RUN_STARTED
  └─ STATE_SNAPSHOT (initial form structure)
  └─ STEP_STARTED (file_parsing)
     └─ TEXT_MESSAGE_CONTENT ("Reading file...")
     └─ TOOL_CALL_START (parse_employee_file)
     └─ TOOL_CALL_ARGS ({text: "..."})
     └─ TOOL_CALL_END
     └─ TOOL_RESULT ({full_name: "...", email: "..."})
  └─ STEP_FINISHED (fields_found: 7)
  └─ STEP_STARTED (missing_detection)
  └─ STEP_FINISHED (missing_count: 2)
  └─ STATE_DELTA (fill available fields × 7)
  └─ STEP_STARTED (collect_field_dob)
     └─ [User provides input]
     └─ TOOL_CALL_* (validate_field)
     └─ STATE_DELTA (update dob)
  └─ STEP_FINISHED
  └─ INTERRUPT (type: approval)
  └─ [User confirms]
RUN_FINISHED
```

### Protocol Status

The system uses **AG-UI protocol exclusively** (legacy events removed):

- **Legacy events removed**: `text`, `form_field`, `progress`, `ready_to_submit`, `done`, `error` no longer emitted
- **AG-UI events only**: All 16 event types are now the single source of truth
- `run_id` is required for all requests - ValueError raised if missing
- Frontend fully migrated to handle AG-UI events only

### State Management with JSON Patch

Form updates use **JSON Patch (RFC 6902)** for efficient incremental updates:

```typescript
// STATE_DELTA example
{
  "type": "STATE_DELTA",
  "delta": [
    { "op": "replace", "path": "/form_data/full_name/value", "value": "Nguyen Van Liam" },
    { "op": "replace", "path": "/form_data/full_name/filled", "value": true }
  ]
}
```

Benefits:

- Only changed properties sent over network
- Reversible operations for undo/redo
- Standard format (RFC 6902)
- Multi-client synchronization support

### Tool Call Visibility

All operations exposed as tool calls for transparency:

```typescript
TOOL_CALL_START (parse_employee_file)
  → TOOL_CALL_ARGS ({text: "<file content>"})
  → TOOL_CALL_END
  → TOOL_RESULT ({full_name: "...", email: "..."})
```

Provides:

- Complete audit trail
- Operation-level debugging
- Performance monitoring
- Error attribution

### Human-in-the-Loop with INTERRUPT

Approval gates use INTERRUPT events instead of custom events:

```typescript
// Approval interrupt
{
  "type": "INTERRUPT",
  "interrupt_type": "approval",
  "message": "All information collected! Please confirm.",
  "resumable": true,
  "context": {
    "employee_data": {...},
    "action_required": "confirm_submission"
  }
}
```

### Migration Status

✅ **Migration Complete - AG-UI Protocol Exclusive** (Phases 0-8)

- Phase 0: ✅ Event models & infrastructure created
- Phase 1: ✅ Dual event emission implemented
- Phase 2: ✅ Frontend AG-UI support added
- Phase 3: ✅ STATE_DELTA migration completed
- Phase 4: ✅ Step lifecycle events implemented
- Phase 5: ✅ Tool call visibility added
- Phase 6: ✅ INTERRUPT for approvals implemented
- Phase 7: ⏭️ Skipped (version negotiation not needed for single-client app)
- Phase 8: ✅ **Legacy events completely removed** - AG-UI protocol is now exclusive

**Current State**: Backend emits only AG-UI events. All legacy event code (`text`, `form_field`, `progress`, `ready_to_submit`, `done`, `error`) has been removed. The `_emit_dual_event()` helper method has been deleted. `run_id` is now required for all requests.

### Key Files

**Backend:**

- `app/models/agui_events.py`: Pydantic models for all 16 event types + EventBuilder utilities
- `app/tools/__init__.py`: Tool call wrapper for operation visibility
- `app/agent.py`: Core agent with AG-UI event emission (requires run_id)
- `main.py`: RUN_STARTED/RUN_FINISHED wrappers in `/chat` endpoint

**Frontend:**

- `lib/api.ts`: Event type definitions and SSE client
- `lib/state-manager.ts`: JSON Patch implementation
- `app/onboarding/page.tsx`: Event handlers for all types

**Tests:**

- `test_agui_events.py`: Unit tests for event builders (23 tests)
- `test_dual_emission.py`: Integration test for dual emission
- `test_interrupt.py`: INTERRUPT event verification

# Multi-Turn Data Collection - Implementation Plan

## 🎯 Feature Overview

### Concept
Agent **chủ động phát hiện** missing fields và **chat để collect** thông tin còn thiếu, thay vì reject hoặc điền "TBD".

### Example Flow
```
User uploads file with 7/9 fields
    ↓
Agent detects: Missing DOB, Phone
    ↓
Agent: "Tôi thấy thiếu 2 thông tin. Cho tôi hỏi nhé?"
    ↓
Agent: "📅 Ngày sinh của bạn? (DD/MM/YYYY)"
User: "15/03/1990"
    ↓
Agent: "✓ Đã lưu DOB!"
Agent: "📱 Số điện thoại?"
User: "+84 912 345 678"
    ↓
Agent: "✓ Perfect! Bây giờ đủ 9/9 fields rồi!"
    ↓
Progressive form filling starts...
```

---

## 🏗️ Architecture Design

### State Machine for Multi-Turn Conversation

```
┌─────────────────────────────────────────────┐
│           AGENT STATE MACHINE               │
├─────────────────────────────────────────────┤
│                                             │
│  [START] File uploaded                      │
│     ↓                                       │
│  [PARSE] Extract available fields           │
│     ↓                                       │
│  [ASSESS] Check missing fields              │
│     ├─→ All fields present → [FILL_FORM]   │
│     └─→ Missing fields → [COLLECT_MODE]    │
│            ↓                                │
│         [ASK_FIELD_1]                       │
│            ↓                                │
│         [WAIT_INPUT] ⏸️ (Paused)            │
│            ↓                                │
│         [VALIDATE_INPUT]                    │
│            ├─→ Valid → Save & Next          │
│            └─→ Invalid → Re-ask             │
│            ↓                                │
│         [ASK_FIELD_2]                       │
│            ↓                                │
│         ... (repeat for each missing)       │
│            ↓                                │
│         [ALL_COLLECTED]                     │
│            ↓                                │
│  [FILL_FORM] Progressive filling            │
│     ↓                                       │
│  [CONFIRM] User approval                    │
│     ↓                                       │
│  [SUBMIT] Complete                          │
│                                             │
└─────────────────────────────────────────────┘
```

---

## 📋 Required Fields Definition

### Field Configuration

Create `backend/app/models/field_config.py`:

```python
from dataclasses import dataclass
from typing import Optional, Callable
from enum import Enum

class FieldType(Enum):
    TEXT = "text"
    EMAIL = "email"
    PHONE = "phone"
    DATE = "date"
    SELECT = "select"

@dataclass
class FieldConfig:
    """Configuration for each onboarding field"""
    name: str
    label: str
    field_type: FieldType
    required: bool
    prompt: str  # Chat prompt to ask user
    validation_pattern: Optional[str] = None
    validation_fn: Optional[Callable] = None
    error_message: str = "Invalid format"
    example: Optional[str] = None
    
    def validate(self, value: str) -> tuple[bool, str]:
        """Validate user input"""
        if not value.strip():
            return False, f"{self.label} không được để trống"
        
        # Use custom validation function if provided
        if self.validation_fn:
            return self.validation_fn(value)
        
        # Use regex pattern
        if self.validation_pattern:
            import re
            if not re.match(self.validation_pattern, value):
                return False, self.error_message
        
        return True, ""

# Define all required fields
REQUIRED_FIELDS = [
    FieldConfig(
        name="full_name",
        label="Họ và tên",
        field_type=FieldType.TEXT,
        required=True,
        prompt="📝 Họ và tên đầy đủ của bạn?",
        example="Nguyễn Văn Liam"
    ),
    FieldConfig(
        name="dob",
        label="Ngày sinh",
        field_type=FieldType.DATE,
        required=True,
        prompt="📅 Ngày sinh của bạn? (DD/MM/YYYY)",
        validation_pattern=r'^\d{2}/\d{2}/\d{4}$',
        error_message="Format phải là DD/MM/YYYY (VD: 15/03/1990)",
        example="15/03/1990"
    ),
    FieldConfig(
        name="email",
        label="Email",
        field_type=FieldType.EMAIL,
        required=True,
        prompt="📧 Email của bạn?",
        validation_pattern=r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$',
        error_message="Email không hợp lệ",
        example="[email protected]"
    ),
    FieldConfig(
        name="phone",
        label="Số điện thoại",
        field_type=FieldType.PHONE,
        required=True,
        prompt="📱 Số điện thoại của bạn?",
        validation_fn=lambda v: (True, "") if len(re.sub(r'\D', '', v)) >= 10 else (False, "Số điện thoại phải có ít nhất 10 chữ số"),
        example="+84 912 345 678 hoặc 0912345678"
    ),
    FieldConfig(
        name="position",
        label="Vị trí công việc",
        field_type=FieldType.TEXT,
        required=True,
        prompt="💼 Vị trí công việc của bạn?",
        example="Senior AI Engineer"
    ),
    FieldConfig(
        name="department",
        label="Phòng ban",
        field_type=FieldType.TEXT,
        required=True,
        prompt="🏢 Phòng ban nào?",
        example="Engineering"
    ),
    FieldConfig(
        name="start_date",
        label="Ngày bắt đầu",
        field_type=FieldType.DATE,
        required=True,
        prompt="📆 Ngày bắt đầu làm việc? (DD/MM/YYYY)",
        validation_pattern=r'^\d{2}/\d{2}/\d{4}$',
        error_message="Format phải là DD/MM/YYYY",
        example="01/03/2024"
    ),
    FieldConfig(
        name="manager_name",
        label="Tên Manager",
        field_type=FieldType.TEXT,
        required=False,  # Optional field
        prompt="👔 Tên Manager của bạn? (Hoặc gõ 'skip' để bỏ qua)",
        example="Aaron Paulus"
    ),
    FieldConfig(
        name="employee_id",
        label="Employee ID",
        field_type=FieldType.TEXT,
        required=False,  # Auto-generated if missing
        prompt="🆔 Employee ID? (Hoặc để tôi tự tạo)",
        example="EH2024001"
    )
]

def get_field_config(field_name: str) -> Optional[FieldConfig]:
    """Get config for a specific field"""
    return next((f for f in REQUIRED_FIELDS if f.name == field_name), None)

def get_required_field_names() -> list[str]:
    """Get list of required field names"""
    return [f.name for f in REQUIRED_FIELDS if f.required]
```

---

## 🤖 Multi-Turn Agent Implementation

### Enhanced Agent with Collection Mode

Update `backend/app/agent.py`:

```python
from app.models.field_config import REQUIRED_FIELDS, get_field_config, get_required_field_names
from collections import defaultdict
import asyncio

# Global storage for multi-turn conversation state
conversation_states = defaultdict(dict)

class MultiTurnOnboardingAgent:
    def __init__(self):
        self.eh_client = EmploymentHeroClient()
    
    async def run(self, input_data: RunAgentInput, request):
        """Execute onboarding with multi-turn collection"""
        encoder = EventEncoder(accept=request.headers.get("accept"))
        run_id = str(uuid.uuid4())
        thread_id = input_data.thread_id
        
        # Get or create conversation state
        if thread_id not in conversation_states:
            conversation_states[thread_id] = {
                "stage": "initial",
                "employee_data": {},
                "missing_fields": [],
                "current_field_index": 0
            }
        
        state = conversation_states[thread_id]
        
        # Handle different stages
        if state["stage"] == "initial":
            # First time - parse file
            file_content = input_data.context.get("file_content")
            if not file_content:
                return self._error_no_file(encoder, thread_id, run_id)
            
            return self._start_collection(
                thread_id, run_id, file_content, encoder, state
            )
        
        elif state["stage"] == "collecting":
            # User provided answer to current field
            user_input = input_data.context.get("user_message", "").strip()
            
            return self._continue_collection(
                thread_id, run_id, user_input, encoder, state
            )
    
    async def _start_collection(self, thread_id, run_id, file_content, encoder, state):
        """Start the collection process"""
        
        async def event_gen():
            yield encoder.encode(RunStartedEvent(
                type=EventType.RUN_STARTED,
                thread_id=thread_id,
                run_id=run_id
            ))
            
            # Parse file
            yield encoder.encode(TextMessageContentEvent(
                content="📄 Đang đọc file của bạn..."
            ))
            
            try:
                parsed_data = parse_employee_info_from_text(file_content)
            except ValueError as e:
                yield encoder.encode(TextMessageContentEvent(
                    content=f"❌ Không thể đọc file: {str(e)}"
                ))
                yield encoder.encode(RunErrorEvent(error=str(e)))
                return
            
            # Identify missing required fields
            required_fields = get_required_field_names()
            missing = [
                field for field in required_fields 
                if field not in parsed_data or not parsed_data[field]
            ]
            
            # Update state
            state["employee_data"] = parsed_data
            state["missing_fields"] = missing
            state["current_field_index"] = 0
            
            if not missing:
                # All fields present - proceed to form filling
                yield encoder.encode(TextMessageContentEvent(
                    content="✅ File đầy đủ! Tất cả thông tin đều có."
                ))
                state["stage"] = "complete"
                
                # Start progressive form filling
                async for event in self._fill_form_progressively(
                    parsed_data, encoder, thread_id
                ):
                    yield event
            
            else:
                # Missing fields - start collection
                filled_count = len(required_fields) - len(missing)
                
                yield encoder.encode(TextMessageContentEvent(
                    content=f"""
📋 **Đã đọc được {filled_count}/{len(required_fields)} thông tin:**

✅ Có sẵn:
{self._format_available_fields(parsed_data)}

❌ Còn thiếu {len(missing)} thông tin:
{self._format_missing_fields(missing)}

💬 Không sao! Tôi sẽ hỏi từng cái một nhé.
"""
                ))
                
                state["stage"] = "collecting"
                
                # Ask first missing field
                await asyncio.sleep(0.5)
                yield encoder.encode(TextMessageContentEvent(
                    content=self._get_field_prompt(missing[0])
                ))
                
                # Update state to wait for input
                yield encoder.encode(StateSnapshotEvent(
                    snapshot={
                        "stage": "awaiting_input",
                        "current_field": missing[0],
                        "progress": f"{filled_count + 1}/{len(required_fields)}"
                    }
                ))
        
        return StreamingResponse(event_gen(), media_type="text/event-stream")
    
    async def _continue_collection(self, thread_id, run_id, user_input, encoder, state):
        """Continue collecting missing fields"""
        
        async def event_gen():
            missing = state["missing_fields"]
            current_index = state["current_field_index"]
            current_field_name = missing[current_index]
            
            # Get field config
            field_config = get_field_config(current_field_name)
            
            # Check for skip
            if user_input.lower() in ['skip', 'bỏ qua', 'next'] and not field_config.required:
                yield encoder.encode(TextMessageContentEvent(
                    content=f"⏭️ Đã bỏ qua {field_config.label}"
                ))
                state["employee_data"][current_field_name] = "TBD"
            
            else:
                # Validate input
                is_valid, error_msg = field_config.validate(user_input)
                
                if not is_valid:
                    # Re-ask with error message
                    yield encoder.encode(TextMessageContentEvent(
                        content=f"""
❌ {error_msg}

{self._get_field_prompt(current_field_name)}
"""
                    ))
                    return
                
                # Save valid input
                state["employee_data"][current_field_name] = user_input
                yield encoder.encode(TextMessageContentEvent(
                    content=f"✅ Đã lưu {field_config.label}: {user_input}"
                ))
            
            # Move to next field
            state["current_field_index"] += 1
            
            if state["current_field_index"] < len(missing):
                # Ask next field
                next_field = missing[state["current_field_index"]]
                required_count = len(get_required_field_names())
                current_progress = required_count - len(missing) + state["current_field_index"] + 1
                
                await asyncio.sleep(0.3)
                yield encoder.encode(TextMessageContentEvent(
                    content=f"\n📊 Progress: {current_progress}/{required_count}\n\n{self._get_field_prompt(next_field)}"
                ))
                
                yield encoder.encode(StateSnapshotEvent(
                    snapshot={
                        "stage": "awaiting_input",
                        "current_field": next_field,
                        "progress": f"{current_progress}/{required_count}"
                    }
                ))
            
            else:
                # All fields collected!
                yield encoder.encode(TextMessageContentEvent(
                    content="""
🎉 **Hoàn tất thu thập thông tin!**

Tất cả {required_count} fields đã đủ. Bây giờ tôi sẽ điền vào form...
"""
                ))
                
                state["stage"] = "complete"
                
                # Auto-generate employee_id if not provided
                if "employee_id" not in state["employee_data"] or not state["employee_data"]["employee_id"]:
                    state["employee_data"]["employee_id"] = generate_employee_id(
                        state["employee_data"]["full_name"],
                        state["employee_data"]["start_date"]
                    )
                    yield encoder.encode(TextMessageContentEvent(
                        content=f"🆔 Đã tự động tạo Employee ID: {state['employee_data']['employee_id']}"
                    ))
                
                # Start progressive form filling
                await asyncio.sleep(0.5)
                async for event in self._fill_form_progressively(
                    state["employee_data"], encoder, thread_id
                ):
                    yield event
        
        return StreamingResponse(event_gen(), media_type="text/event-stream")
    
    async def _fill_form_progressively(self, employee_data, encoder, thread_id):
        """Progressive form filling (same as before)"""
        form_id = f"form_{uuid.uuid4()}"
        
        # Show empty form
        yield encoder.encode(ToolCallStartEvent(
            tool_call_id=form_id,
            tool_name="show_onboarding_form",
            is_client_tool=True
        ))
        
        yield encoder.encode(ToolCallEndEvent(
            tool_call_id=form_id,
            args={
                "title": "Employee Onboarding Form",
                "fields": {
                    field: {"label": get_field_config(field).label, "value": "", "loading": False}
                    for field in employee_data.keys()
                },
                "show_confirm": False,
                "processing": False
            }
        ))
        
        # Progressive filling
        for field_name, field_value in employee_data.items():
            yield encoder.encode(StateDeltaEvent(
                delta=[{
                    "op": "replace",
                    "path": f"/form_data/{field_name}",
                    "value": {
                        "label": get_field_config(field_name).label,
                        "value": field_value,
                        "filled": True
                    }
                }]
            ))
            await asyncio.sleep(0.2)
        
        # Show confirm button
        yield encoder.encode(StateDeltaEvent(
            delta=[{"op": "replace", "path": "/show_confirm", "value": True}]
        ))
        
        # Wait for confirmation
        approval = await pending_approvals[form_id].get()
        
        if approval.get("confirmed"):
            # Submit
            result = submit_onboarding(employee_data["employee_id"], employee_data)
            confirmation = get_confirmation(result["confirmation_id"])
            
            yield encoder.encode(TextMessageContentEvent(
                content=f"🎉 Onboarding hoàn tất! Mã xác nhận: {confirmation['code']}"
            ))
            
            yield encoder.encode(RunFinishedEvent(
                thread_id=thread_id,
                run_id=str(uuid.uuid4())
            ))
        
        # Clean up state
        if thread_id in conversation_states:
            del conversation_states[thread_id]
    
    def _get_field_prompt(self, field_name: str) -> str:
        """Get chat prompt for a field"""
        field = get_field_config(field_name)
        prompt = f"{field.prompt}"
        if field.example:
            prompt += f"\n💡 Ví dụ: {field.example}"
        return prompt
    
    def _format_available_fields(self, data: dict) -> str:
        """Format available fields for display"""
        lines = []
        for field_name, value in data.items():
            field = get_field_config(field_name)
            if field:
                lines.append(f"• {field.label}: {value}")
        return "\n".join(lines)
    
    def _format_missing_fields(self, missing: list[str]) -> str:
        """Format missing fields for display"""
        lines = []
        for field_name in missing:
            field = get_field_config(field_name)
            if field:
                lines.append(f"• {field.label}")
        return "\n".join(lines)
```

---

## 🎨 Frontend: Chat Input Handler

### Update Main Page for Multi-Turn

Update `frontend/app/onboarding/page.tsx`:

```typescript
'use client'

import { useState, useEffect } from 'react'
import { useCoAgent, useRenderToolCall } from '@copilotkit/react-core'
import { CopilotChat } from '@copilotkit/react-ui'
import { OnboardingForm } from '@/components/OnboardingForm'

export default function OnboardingPage() {
  const [uploadedFile, setUploadedFile] = useState(null)
  const [conversationMode, setConversationMode] = useState<'idle' | 'collecting' | 'form_filling'>('idle')
  
  const { state } = useCoAgent({
    name: 'onboarding_agent',
    initialState: {
      stage: 'idle',
      current_field: null,
      progress: '0/9'
    }
  })
  
  // Detect when we enter collection mode
  useEffect(() => {
    if (state.stage === 'awaiting_input') {
      setConversationMode('collecting')
    } else if (state.stage === 'form_filling') {
      setConversationMode('form_filling')
    }
  }, [state.stage])
  
  // Register form renderer
  useRenderToolCall({
    name: 'show_onboarding_form',
    render: ({ args, result }) => {
      const formData = state.form_data || args.fields
      const showConfirm = state.show_confirm || args.show_confirm
      
      return (
        <OnboardingForm
          title={args.title}
          fields={formData}
          show_confirm={showConfirm}
          processing={args.processing}
          onConfirm={(confirmed) => {
            result({ confirmed })
          }}
        />
      )
    }
  })
  
  return (
    <div className="container mx-auto p-4 max-w-4xl">
      <h1 className="text-3xl font-bold mb-4">
        🤖 AI Onboarding Assistant
      </h1>
      
      {/* File Upload Section */}
      <div className="mb-6 p-6 bg-blue-50 rounded-lg border-2 border-blue-200">
        {/* ... file upload UI ... */}
      </div>
      
      {/* Progress Indicator during collection */}
      {conversationMode === 'collecting' && (
        <div className="mb-4 p-4 bg-yellow-50 border-2 border-yellow-400 rounded-lg">
          <div className="flex items-center justify-between mb-2">
            <span className="font-semibold">💬 Đang thu thập thông tin</span>
            <span className="text-sm font-mono">{state.progress}</span>
          </div>
          
          {state.current_field && (
            <div className="text-sm text-gray-700">
              Đang hỏi: <strong>{state.current_field}</strong>
            </div>
          )}
          
          {/* Progress bar */}
          <div className="mt-3 w-full bg-gray-200 rounded-full h-2">
            <div 
              className="bg-yellow-500 h-2 rounded-full transition-all duration-300"
              style={{ 
                width: `${(parseInt(state.progress.split('/')[0]) / parseInt(state.progress.split('/')[1])) * 100}%` 
              }}
            />
          </div>
        </div>
      )}
      
      {/* Chat Interface */}
      <CopilotChat
        labels={{
          title: "Onboarding Assistant",
          initial: uploadedFile 
            ? "✅ File đã upload! Gõ 'Xử lý file' để bắt đầu."
            : "Upload file thông tin (.txt) để bắt đầu."
        }}
        className="h-[600px]"
        // Enable text input during collection mode
        disabled={conversationMode === 'form_filling'}
      />
      
      {/* Instructions */}
      <div className="mt-4 p-4 bg-gray-50 rounded-lg text-sm">
        <p className="font-semibold mb-2">💡 Hướng dẫn:</p>
        <ol className="list-decimal list-inside space-y-1">
          <li>Upload file .txt (có thể thiếu vài fields)</li>
          <li>Agent sẽ phát hiện fields nào thiếu</li>
          <li>Chat để điền từng field còn thiếu</li>
          <li>Agent fill form progressively</li>
          <li>Confirm và submit!</li>
        </ol>
      </div>
    </div>
  )
}
```

---

## 📊 Multi-Turn Conversation Flow

### Detailed State Transitions

```
STATE 1: INITIAL
└─→ User uploads file
    └─→ Transition to: PARSING

STATE 2: PARSING
└─→ Agent parses file
    ├─→ All fields present → Transition to: FORM_FILLING
    └─→ Missing fields → Transition to: COLLECTING (field 0)

STATE 3: COLLECTING (field index i)
└─→ Agent asks for field[i]
    └─→ Emit: "Awaiting input for field[i]"
        └─→ User provides input
            ├─→ Valid → Save → i++
            │   ├─→ i < missing.length → Ask field[i]
            │   └─→ i = missing.length → Transition to: FORM_FILLING
            └─→ Invalid → Re-ask field[i]

STATE 4: FORM_FILLING
└─→ Progressive fill animation
    └─→ Transition to: AWAITING_CONFIRMATION

STATE 5: AWAITING_CONFIRMATION
└─→ User clicks Confirm/Cancel
    ├─→ Confirm → Transition to: SUBMITTING
    └─→ Cancel → Transition to: CANCELLED

STATE 6: SUBMITTING
└─→ Submit to mock API
    └─→ Transition to: COMPLETED

STATE 7: COMPLETED
└─→ Show success
    └─→ END
```

---

## 🧪 Testing Scenarios

### Test Case 1: Complete File
```
File:
Name: Nguyễn Văn Liam
DOB: 15/03/1990
Email: [email protected]
Phone: +84 912 345 678
Position: Senior AI Engineer
Department: Engineering
Start Date: 01/03/2024
Manager: Aaron Paulus

Expected:
→ "✅ File đầy đủ!"
→ Progressive fill immediately
→ No collection needed
```

### Test Case 2: Missing 2 Fields
```
File:
Name: Nguyễn Văn Liam
Email: [email protected]
Position: Senior AI Engineer
Department: Engineering
Start Date: 01/03/2024
Manager: Aaron Paulus
(Missing: DOB, Phone)

Expected:
Agent: "Thiếu 2 thông tin: Ngày sinh, Số điện thoại"
Agent: "📅 Ngày sinh của bạn?"
User: "15/03/1990"
Agent: "✓ Đã lưu! 📱 Số điện thoại?"
User: "0912345678"
Agent: "✓ Hoàn tất! Điền form..."
```

### Test Case 3: Invalid Input
```
Agent: "📅 Ngày sinh? (DD/MM/YYYY)"
User: "15-3-90"
Agent: "❌ Format phải là DD/MM/YYYY. Thử lại?"
User: "15/03/1990"
Agent: "✓ Đã lưu!"
```

### Test Case 4: Skip Optional Field
```
Agent: "👔 Tên Manager? (Hoặc 'skip')"
User: "skip"
Agent: "⏭️ Đã bỏ qua Manager"
Agent: "🆔 Employee ID? (Hoặc để tôi tự tạo)"
User: ""
Agent: "✓ Đã tự tạo: EH2024NVL5678"
```

### Test Case 5: All Fields Missing
```
File: (empty or minimal)

Expected:
Agent: "File không có thông tin. Tôi sẽ hỏi tất cả nhé!"
Agent: "📝 Họ và tên?"
User: "Nguyễn Văn Liam"
Agent: "✓ Đã lưu! 📅 Ngày sinh?"
... (continues for all 9 fields)
```

---

## 🎯 Integration with Backend Endpoint

### Update FastAPI Main

Update `backend/main.py`:

```python
from app.agent import MultiTurnOnboardingAgent

# Use multi-turn agent instead
onboarding_agent = MultiTurnOnboardingAgent()

@app.post("/onboarding-agent")
async def onboarding(input_data: RunAgentInput, request: Request):
    """
    AG-UI endpoint with multi-turn support
    
    Context can contain:
    - file_id: For initial file upload
    - user_message: For multi-turn conversation
    """
    # Check if this is a continuation of conversation
    thread_id = input_data.thread_id
    
    # Inject file content if file_id provided
    file_id = input_data.context.get("file_id")
    if file_id and file_id in uploaded_files:
        input_data.context["file_content"] = uploaded_files[file_id]["content"]
    
    # Run agent (handles both initial and continuation)
    return await onboarding_agent.run(input_data, request)
```

---

## 💾 Conversation State Persistence

### Redis-based State (Production)

For production, replace in-memory dict with Redis:

```python
import redis
import json

redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)

class ConversationStateManager:
    @staticmethod
    def get_state(thread_id: str) -> dict:
        """Get conversation state from Redis"""
        state_json = redis_client.get(f"conv:{thread_id}")
        if state_json:
            return json.loads(state_json)
        return {
            "stage": "initial",
            "employee_data": {},
            "missing_fields": [],
            "current_field_index": 0
        }
    
    @staticmethod
    def save_state(thread_id: str, state: dict):
        """Save conversation state to Redis"""
        redis_client.setex(
            f"conv:{thread_id}",
            3600,  # Expire after 1 hour
            json.dumps(state)
        )
    
    @staticmethod
    def clear_state(thread_id: str):
        """Clear conversation state"""
        redis_client.delete(f"conv:{thread_id}")

# Usage in agent
state = ConversationStateManager.get_state(thread_id)
# ... modify state ...
ConversationStateManager.save_state(thread_id, state)
```

---

## 📈 Progress Visualization

### Frontend Progress Component

Create `frontend/components/CollectionProgress.tsx`:

```typescript
interface CollectionProgressProps {
  currentField: string
  totalFields: number
  completedFields: number
  fieldLabel: string
}

export function CollectionProgress({
  currentField,
  totalFields,
  completedFields,
  fieldLabel
}: CollectionProgressProps) {
  const progress = (completedFields / totalFields) * 100
  
  return (
    <div className="bg-gradient-to-r from-yellow-50 to-orange-50 border-2 border-yellow-400 rounded-lg p-4 mb-4">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center">
          <span className="text-2xl mr-2">💬</span>
          <span className="font-semibold">Thu thập thông tin</span>
        </div>
        <span className="text-sm font-mono bg-white px-3 py-1 rounded-full">
          {completedFields}/{totalFields}
        </span>
      </div>
      
      <div className="mb-3">
        <p className="text-sm text-gray-700">
          Đang hỏi: <strong className="text-orange-700">{fieldLabel}</strong>
        </p>
      </div>
      
      {/* Progress bar */}
      <div className="w-full bg-gray-200 rounded-full h-3 overflow-hidden">
        <div 
          className="bg-gradient-to-r from-yellow-500 to-orange-500 h-3 rounded-full transition-all duration-500 ease-out"
          style={{ width: `${progress}%` }}
        />
      </div>
      
      <div className="mt-2 text-xs text-gray-600 text-right">
        {progress.toFixed(0)}% hoàn thành
      </div>
    </div>
  )
}
```

---

## 🎬 Complete Demo Flow

### Scenario: File Missing DOB and Phone

```
[User uploads file with 7/9 fields]

Agent: 
"📋 Đã đọc được 7/9 thông tin:

✅ Có sẵn:
• Họ và tên: Nguyễn Văn Liam
• Email: [email protected]
• Vị trí: Senior AI Engineer
• Phòng ban: Engineering
• Ngày bắt đầu: 01/03/2024
• Manager: Aaron Paulus
• Employee ID: EH2024001

❌ Còn thiếu 2 thông tin:
• Ngày sinh
• Số điện thoại

💬 Không sao! Tôi sẽ hỏi từng cái một nhé."

[Wait 0.5s]

Agent:
"📅 Ngày sinh của bạn? (DD/MM/YYYY)
💡 Ví dụ: 15/03/1990"

[UI shows: Progress 7/9 | Đang hỏi: Ngày sinh]

User: "15/03/1990"

Agent:
"✅ Đã lưu Ngày sinh: 15/03/1990

📊 Progress: 8/9

📱 Số điện thoại của bạn?
💡 Ví dụ: +84 912 345 678 hoặc 0912345678"

[UI shows: Progress 8/9 | Đang hỏi: Số điện thoại]

User: "0912345678"

Agent:
"✅ Đã lưu Số điện thoại: 0912345678

🎉 Hoàn tất thu thập thông tin!

Tất cả 9 fields đã đủ. Bây giờ tôi sẽ điền vào form..."

[Form appears empty]

[Progressive filling starts]
Name:      Nguyễn Văn Liam ✓
DOB:       15/03/1990 ✓
Email:     [email protected] ✓
Phone:     0912345678 ✓
...

[Confirm button appears]

User clicks: [✅ Confirm]

Agent:
"🎉 Onboarding hoàn tất!
Mã xác nhận: CONF-EH2024001"
```

---

## 🔧 Troubleshooting

### Issue: State not persisting between messages

**Solution:** Use Redis or database instead of in-memory dict

```python
# Replace
conversation_states = defaultdict(dict)

# With
state = ConversationStateManager.get_state(thread_id)
```

### Issue: User input not captured

**Check CopilotKit config:**
```typescript
<CopilotKit
  runtimeUrl="..."
  // Make sure messages are sent to backend
  sendMessage={(message) => {
    // This should POST to /onboarding-agent with user_message in context
  }}
>
```

### Issue: Validation not working

**Debug field config:**
```python
field = get_field_config("dob")
is_valid, error = field.validate("15-03-1990")
print(f"Valid: {is_valid}, Error: {error}")
```

---

## 📊 Summary

### What We Built

1. ✅ **Field Configuration System**
   - Define all 9 required fields
   - Validation rules per field
   - Custom prompts for each

2. ✅ **Multi-Turn State Machine**
   - Track conversation state
   - Handle field collection sequentially
   - Validate each input

3. ✅ **Smart Agent Logic**
   - Detect missing fields automatically
   - Ask one field at a time
   - Re-ask if validation fails
   - Auto-generate optional fields

4. ✅ **Progress Visualization**
   - Show completion percentage
   - Display current field
   - Animated progress bar

5. ✅ **Integration with Progressive Form**
   - Collection completes → Form filling starts
   - Seamless transition

### Benefits

- ✅ User doesn't need perfect file
- ✅ Natural conversation flow
- ✅ Validates input in real-time
- ✅ Skip optional fields
- ✅ Professional UX with progress tracking
- ✅ **Truly agentic behavior!**

---

**Implementation Time:** +2 days to POC
**Result:** Intelligent chatbot that can handle incomplete data! 🤖🎉

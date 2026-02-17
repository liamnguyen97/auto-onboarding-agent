# Enhancement Plan: Align Streaming With AG-UI-ish Event Model

## Goals
- Chuẩn hóa event lifecycle để frontend biết rõ “run bắt đầu/kết thúc/lỗi”.
- Dùng `ready_to_submit` làm signal bật nút Confirm, thay vì suy luận “đủ field”.
- Loại bỏ hardcode backend URL ở confirm submit.
- Giữ backward-compatible để không phá flow hiện tại.

## Non-Goals
- Không rewrite agent logic/state machine.
- Không implement đầy đủ 16 event types chuẩn AG-UI ngay lập tức.
- Không thay đổi UI/UX lớn ngoài việc dựa vào signal chuẩn hơn.

## Phase 1: Backend Lifecycle Events (SSE wrapper)
### Files
- `backend/main.py`

### Changes
- Update function `chat()` / `event_stream()` để:
- Emit `run_started` ở đầu stream:
  - Payload gợi ý: `{ "type": "run_started", "run_id": "...", "thread_id": "...", "ts": "..." }`
- Emit `run_finished` ở cuối stream:
  - Payload gợi ý: `{ "type": "run_finished", "run_id": "...", "thread_id": "...", "ts": "..." }`
- Emit `run_error` khi exception:
  - Payload gợi ý: `{ "type": "run_error", "run_id": "...", "thread_id": "...", "message": "..." }`
- Giữ event `done` hiện tại trong một thời gian (deprecated) để FE cũ không break.

### Why
- Hiện tại FE chỉ có `done` (emit bởi wrapper), không phân biệt “agent run started/finished” theo chuẩn lifecycle.
- Khi thêm tool calls/step events sau này, FE sẽ dễ mở rộng hơn.

## Phase 2: Frontend Event Types + Stream Stop Condition
### Files
- `frontend/lib/api.ts`

### Changes
- Update `AgentEvent` union type để thêm:
  - `run_started`, `run_finished`, `run_error`, `ready_to_submit`
  - Optional fields: `run_id?: string`, `thread_id?: string`, `ts?: string`
- Update `streamChatResponse()`:
  - Stop stream khi gặp `run_finished` (vẫn stop khi gặp `done` để backward-compatible).

### Why
- Có lifecycle giúp UI show loading/progress chính xác hơn.

## Phase 3: FE Handles `ready_to_submit` + Remove Confirm URL Hardcode
### Files
- `frontend/app/onboarding/page.tsx`
- `frontend/lib/api.ts`

### Changes
- Add state mới ở page: `canSubmit` (boolean) hoặc `submissionStage`.
- Update `handleAgentEvent()` để handle `ready_to_submit`:
  - `setCanSubmit(true)` và (tuỳ) set `conversationStage='complete'`.
- Add helper `confirmOnboarding(threadId)` trong `frontend/lib/api.ts` dùng `API_BASE_URL`.
- Update `handleConfirmSubmit()` để gọi `confirmOnboarding(threadId)` thay vì hardcode `http://localhost:8000`.

### Why
- Backend đã emit `ready_to_submit` nhưng FE đang ignore.
- Hardcode URL làm `.env.local` mất tác dụng ở confirm call.

## Phase 4: Confirm Button Gating Uses `canSubmit`
### Files
- `frontend/components/OnboardingForm.tsx`
- `frontend/app/onboarding/page.tsx`

### Changes
- Update `OnboardingForm` props để nhận `canConfirm` (hoặc `canSubmit`).
- Hiển thị nút Confirm dựa trên `canConfirm` thay vì `ALL_FIELDS.every(...)`.

### Why
- “Đủ field hiển thị” không đảm bảo backend state machine đã chuyển sang `awaiting_confirmation`.
- Dựa vào signal backend giúp contract rõ ràng (backend quyết định readiness).

## Optional Phase 5: Step Events (Debug/UX)
### Files
- `backend/app/agent_llm.py`
- `backend/app/agent.py`
- `frontend/app/onboarding/page.tsx`

### Changes
- Emit `step_started` / `step_finished` cho các bước:
  - `parse_file`, `detect_missing`, `collect_field:<name>`, `fill_form`
- FE hiển thị step status nhỏ (debug-friendly).

### Why
- Khi flow phức tạp hơn, step events giúp trace và giải thích UX tốt hơn.


Note: Hiện tại codebase chỉ đang dùng custom SSE events đơn giản text, form_field, progress, done, error (+ ready_to_submit từ backend nhưng FE chưa handle). Tiếp theo sẽ applu AG-UI protocol 

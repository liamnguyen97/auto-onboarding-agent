# Tài liệu kỹ thuật: AG-UI Multi-Turn Onboarding Assistant

## 1. Tổng quan
Dự án này là một **trợ lý onboarding nhân sự** có khả năng đọc dữ liệu từ file text, tự phát hiện thiếu thông tin và **hỏi bổ sung theo hội thoại nhiều lượt** (multi-turn). Sau khi đủ dữ liệu, hệ thống tự động điền form và cho phép xác nhận nộp onboarding.

Mục tiêu chính là **giảm ma sát khi onboarding**: không bắt người dùng tự điền lại toàn bộ, không từ chối file thiếu dữ liệu, mà hướng dẫn thu thập thiếu sót một cách tự nhiên.

Điểm thiết kế quan trọng: **UI được cập nhật theo event** qua **Server-Sent Events (SSE)**, sử dụng **AG-UI Protocol** (vocabulary event chuẩn hoá) để:
- Stream nội dung chat (`TEXT_MESSAGE_CONTENT`)
- Đồng bộ state UI (snapshot + JSON Patch delta: `STATE_SNAPSHOT`, `STATE_DELTA`)
- Quan sát lifecycle run/step/tool (`RUN_*`, `STEP_*`, `TOOL_CALL_*`)
- Chặn luồng để xin xác nhận người dùng (`INTERRUPT`)

## 2. Bài toán giải quyết
Trong quy trình onboarding, dữ liệu thường:
- Thiếu trường bắt buộc (DOB, Phone, …)
- Không đồng nhất format
- Người dùng không muốn nhập lại từ đầu

Hệ thống giải quyết bằng cách:
1. **Parse dữ liệu hiện có** trong file
2. **Xác định trường còn thiếu**
3. **Hỏi lần lượt từng trường** với validation
4. **Điền form tự động** khi có dữ liệu
5. **Xác nhận & submit**

## 3. Cách tiếp cận
### 3.1 Agent đa lượt (multi-turn)
Agent duy trì state theo `thread_id` để nhớ:
- Dữ liệu đã có
- Danh sách trường thiếu
- Trường đang hỏi
- Trạng thái hội thoại (initial/collecting/complete/awaiting_confirmation)

### 3.2 Hai chế độ agent
- **Basic (rule-based)**: dùng regex + validation cứng
- **LLM (OpenAI)**: sinh câu hỏi tự nhiên, trích xuất dữ liệu từ text tự do

Chế độ agent chọn bằng biến môi trường `AGENT_MODE`:
- `basic`: không cần API key
- `llm`: cần `OPENAI_API_KEY`

## 4. Kiến trúc hệ thống
```
backend/          # FastAPI
  app/
    agent.py      # Agent rule-based
    agent_llm.py  # Agent LLM
    llm_agent.py  # Wrapper gọi OpenAI
    tools/        # Wrapper emit TOOL_CALL_* events
    models/
      field_config.py
      agui_events.py  # Event types + EventBuilder + helpers (JSON Patch)
    utils/
      parser.py   # Parse file + generate ID
      mock_api.py # Mock submit

frontend/         # Next.js + React
  app/onboarding/ # Trang chính
  components/     # Chat, Form, Progress
  lib/api.ts      # API client + SSE parser + AgentEvent types
  lib/state-manager.ts # JSON Patch utilities (RFC 6902)
```

## 5. Dữ liệu & cấu hình trường
File `backend/app/models/field_config.py` định nghĩa 9 trường:
- `full_name`
- `dob`
- `email`
- `phone`
- `position`
- `department`
- `start_date`
- `manager_name` (optional)
- `employee_id` (optional, auto-generate)

Mỗi trường có:
- `prompt` (câu hỏi)
- `validation_pattern` hoặc `validation_fn`
- `example`

## 6. Luồng xử lý backend
### 6.1 Upload file
`POST /upload`
- Chỉ nhận `.txt`
- Lưu nội dung vào bộ nhớ
- Trả về `file_id`

### 6.2 Chat multi-turn
`POST /chat` (SSE stream, `text/event-stream`)
- Client gửi JSON: `{ thread_id, message, file_id? }`
- Backend tạo `run_id` cho mỗi request và stream **AG-UI Protocol events** theo format SSE:
  ```text
  data: {JSON}\n\n
  ```

Các event thực sự đang dùng trong codebase hiện tại:
- **Run lifecycle**: `RUN_STARTED`, `RUN_FINISHED`, (lỗi: `RUN_ERROR`) – do `backend/main.py` emit.
- **State sync**:
  - `STATE_SNAPSHOT`: snapshot state ban đầu (hiện chỉ basic agent emit khi `stage == "initial"`).
  - `STATE_DELTA`: JSON Patch (RFC 6902) để cập nhật `form_data` theo kiểu “progressive fill”.
- **Steps**: `STEP_STARTED`, `STEP_FINISHED` (vd: `file_parsing`, `missing_detection`, `collect_field_<field>`).
- **Chat content**: `TEXT_MESSAGE_CONTENT` (agent trả text để render trong khung chat).
- **Tool visibility (basic agent)**: `TOOL_CALL_START/ARGS/END`, `TOOL_RESULT` cho parse/validate.
- **Human-in-the-loop**: `INTERRUPT`
  - `interrupt_type="validation_error"`: input sai → yêu cầu nhập lại
  - `interrupt_type="approval"`: đã đủ dữ liệu → yêu cầu user review/confirm

### 6.3 Confirm onboarding
`POST /confirm-onboarding/{thread_id}`
- Chỉ cho phép khi `stage` là `awaiting_confirmation` hoặc `complete`
- Nếu thiếu `employee_id` thì auto-generate
- Submit bằng mock API

## 7. Technical: Frontend ↔ Backend giao tiếp như thế nào
### 7.1 Contract tổng quan
Frontend gọi backend qua HTTP theo 3 phase:
1. **Upload file**: `POST /upload` để lấy `file_id`
2. **Chat + stream event**: `POST /chat` trả về **SSE stream** gồm nhiều event JSON theo **AG-UI Protocol** để cập nhật UI realtime (chat/form/progress/lifecycle)
3. **Confirm submit**: `POST /confirm-onboarding/{thread_id}` khi user bấm xác nhận

Các tham số quan trọng:
- `thread_id`: định danh 1 phiên hội thoại + state machine ở backend. Frontend tạo 1 lần lúc load page (ví dụ `thread-${Date.now()}`).
- `file_id`: tham chiếu file đã upload, dùng để backend lấy `file_content` cho lần chat đầu tiên.

### 7.2 SSE parsing (Frontend)
`frontend/lib/api.ts` implement `streamChatResponse()` dưới dạng async generator:
- `fetch(POST /chat)` → lấy `response.body.getReader()`
- buffer chunk → split theo `\n\n`
- mỗi message bắt đầu bằng `data: ` → parse JSON → yield event
- dừng khi gặp `RUN_FINISHED`

### 7.3 AG-UI “State Sync”: snapshot + JSON Patch delta
AG-UI Protocol coi UI là một state tree, backend có thể:
- gửi **snapshot đầy đủ** (`STATE_SNAPSHOT`) để khởi tạo state
- gửi **delta** (`STATE_DELTA`) bằng JSON Patch để update incremental

State shape mà backend basic agent khởi tạo (xem `backend/app/agent.py`):
- `snapshot.conversation`: `{ stage, current_field_index, missing_fields }`
- `snapshot.form_data`: map field → `{ name, label, value, filled }`
- `snapshot.ui`: `{ show_confirm_button, submission_ready }` (hiện chưa được frontend sử dụng trực tiếp)

JSON Patch path dùng để “progressive fill” (xem `backend/app/models/agui_events.py` helper):
- `/form_data/<field_name>/value`
- `/form_data/<field_name>/filled`

Ví dụ event delta (rút gọn):
```json
{
  "type": "STATE_DELTA",
  "run_id": "...",
  "thread_id": "thread-...",
  "delta": [
    { "op": "replace", "path": "/form_data/dob/value", "value": "15/03/1990" },
    { "op": "replace", "path": "/form_data/dob/filled", "value": true }
  ]
}
```

Frontend hiện apply delta theo cách “special-case” cho `/form_data/...` trong `frontend/app/onboarding/page.tsx` (function `applyStateDelta()`).

### 7.4 Mapping event → UI (Frontend)
`frontend/app/onboarding/page.tsx` xử lý một subset event:
- `TEXT_MESSAGE_CONTENT` → append message vào chat
- `STATE_SNAPSHOT` → init `formFields` (label/value/filled)
- `STATE_DELTA` → update từng field (tạo cảm giác “điền dần”)
- `STEP_STARTED` (nếu có `metadata.progress`) → set progress (current/total)
- `RUN_FINISHED` → reset progress, đánh dấu run xong
- `INTERRUPT` (approval) → coi như đã sẵn sàng confirm

Ghi chú quan trọng theo code hiện tại:
- UI progress bar chỉ render khi `conversationStage === "collecting"`; hiện tại page chưa set stage này khi vào collection (nên progress UI có thể không hiển thị dù backend có gửi metadata.progress).
- `currentFieldLabel` cũng chưa được set từ `STEP_STARTED.metadata.field_label`.

### 7.5 Submit/Confirm (POST /confirm-onboarding/{thread_id})
Sau khi form đã được điền đủ, frontend bật nút `Confirm & Submit Onboarding` và gọi endpoint confirm để “submit” dữ liệu.
Kết quả trả về gồm `employee_id`, `confirmation_code`, `submitted_at` (mock) để UI hiển thị.
Lưu ý implementation hiện tại:
- API confirm trong UI đang gọi hardcode `http://localhost:8000/confirm-onboarding/...` (không dùng `NEXT_PUBLIC_API_URL`).
- Frontend bật nút confirm dựa trên `ALL_FIELDS.every(...filled)` trong `frontend/components/OnboardingForm.tsx` (không dựa trực tiếp vào `INTERRUPT` hay `ui.submission_ready`).
- `employee_id` có thể được backend auto-generate nhưng hiện không hiển thị trong form (frontend form đang hiển thị 8 fields và bỏ `employee_id`).

## 8. Workflow và diagrams
### 8.1 Workflow end-to-end (high level)
```mermaid
flowchart TD
  A[User mở /onboarding] --> B[Upload .txt]
  B --> C[POST /upload -> file_id]
  C --> D[POST /chat (message='Xử lý file', file_id)]
  D --> E[Backend emits RUN_STARTED]
  E --> F[Agent parse file (STEP file_parsing)]
  F --> G[Agent detect missing (STEP missing_detection)]
  G --> H[Emit STATE_DELTA fill field có sẵn]
  H --> I{Thiếu required fields?}
  I -- Không --> Q[Fill remaining (STATE_DELTA) + INTERRUPT approval]
  I -- Có --> K[Emit TEXT_MESSAGE_CONTENT + hỏi field thiếu #1]
  K --> J[User trả lời trong chat]
  J --> L[POST /chat (message=user_input)]
  L --> M{Validate/Extract OK?}
  M -- Sai --> N[Emit INTERRUPT validation_error + TEXT_MESSAGE_CONTENT hỏi lại]
  M -- Đúng --> O[Emit STATE_DELTA update field + hỏi field tiếp theo]
  O --> P{Đã đủ tất cả required?}
  P -- Chưa --> K
  P -- Đủ --> Q
  Q --> R[RUN_FINISHED]
  R --> S[User bấm Confirm]
  S --> T[POST /confirm-onboarding/{thread_id}]
  T --> U[Mock submit -> confirmation_code]
  U --> V[UI hiển thị Success]
```

### 8.2 Sequence diagram (frontend-backend)
```mermaid
sequenceDiagram
  autonumber
  actor U as User
  participant FE as Frontend (Next.js)
  participant BE as Backend (FastAPI)
  participant AG as Agent (basic/llm)
  participant MK as Mock API

  U->>FE: Upload employee.txt
  FE->>BE: POST /upload (multipart)
  BE-->>FE: { file_id, filename }

  FE->>BE: POST /chat {thread_id, message:\"Xử lý file\", file_id}
  BE-->>FE: data: RUN_STARTED
  BE->>AG: process_message(thread_id, file_content)
  loop SSE events
    AG-->>BE: event {type:\"TEXT_MESSAGE_CONTENT\"|\"STATE_DELTA\"|\"STEP_*\"|\"TOOL_CALL_*\"|\"INTERRUPT\"}
    BE-->>FE: data: {event}
    FE->>FE: Update chat/progress/form
  end
  BE-->>FE: data: RUN_FINISHED

  opt Missing fields flow
    U->>FE: Answer missing field
    FE->>BE: POST /chat {thread_id, message:user_input}
    BE-->>FE: data: RUN_STARTED
    BE->>AG: continue_collection(thread_id, user_input)
    loop SSE events
      AG-->>BE: event {type:\"TEXT_MESSAGE_CONTENT\"|\"STATE_DELTA\"|\"STEP_*\"|\"INTERRUPT\"}
      BE-->>FE: data: {event}
      FE->>FE: Update chat/progress/form
    end
    BE-->>FE: data: RUN_FINISHED
  end

  U->>FE: Click \"Confirm & Submit\"
  FE->>BE: POST /confirm-onboarding/{thread_id}
  BE->>MK: submit_onboarding(employee_id, employee_data)
  MK-->>BE: { confirmation_id }
  BE-->>FE: { employee_id, confirmation_code, submitted_at }
  FE-->>U: Show success message
```

## 9. Luồng UI / Workflow (tóm tắt)
1. User upload file `.txt`
2. Backend parse và trả ra các field có sẵn
3. UI điền form ngay các field có sẵn
4. Agent hỏi lần lượt field còn thiếu
5. UI hiển thị tiến độ và cập nhật form realtime
6. Khi đủ dữ liệu, UI hiện nút “Confirm & Submit”
7. Submit thành công và trả confirmation code

## 10. Công nghệ sử dụng
### Backend
- **FastAPI** (Python)
- **OpenAI SDK** (LLM mode)
- **SSE Streaming** cho chat realtime

### Frontend
- **Next.js 14**
- **React 18**
- **TypeScript**
- **TailwindCSS**

### Storage
- In-memory (development)
- Có định hướng Redis (production)

## 11. Cấu hình môi trường
### Backend `.env`
- `OPENAI_API_KEY` (bắt buộc nếu `AGENT_MODE=llm`)
- `AGENT_MODE=llm|basic`
- Khuyến nghị: không commit API key vào repo; inject qua secret manager/CI env

### Frontend `.env.local`
- `NEXT_PUBLIC_API_URL=http://localhost:8000`

## 12. Ưu điểm chính
- Trải nghiệm tự nhiên (chat + form live)
- Không reject file thiếu dữ liệu
- Validation rõ ràng
- Có thể mở rộng thêm field hoặc rule

## 13. Hạn chế hiện tại
- State lưu in-memory (mất nếu restart)
- File chỉ hỗ trợ `.txt` định dạng đơn giản
- LLM mode phụ thuộc OpenAI API
- UI confirm đang hardcode URL backend (không dùng `NEXT_PUBLIC_API_URL`)
- LLM agent hiện chưa emit `STATE_SNAPSHOT` (frontend sẽ tự tạo field với label mặc định khi nhận `STATE_DELTA`)
- Progress UI chưa được “wire” đầy đủ (chưa set `conversationStage='collecting'` khi nhận `STEP_STARTED.metadata.progress`)

## 14. Hướng mở rộng
- Thêm parser cho PDF/Excel
- Persist state bằng Redis
- Tích hợp API thật thay vì `mock_api`
- Hỗ trợ đa ngôn ngữ

---

Tài liệu này mô tả đúng theo codebase hiện tại và có thể dùng làm nền cho tài liệu kỹ thuật/hand-off.


Plan Học Codebase Theo Phase (Step-by-step)

Phase 0: Setup & Chạy Demo (0.5 ngày)

Đọc README.md (line 1) và QUICK_START.md (line 1), chạy backend + frontend theo đúng hướng dẫn.
Test 3 file mẫu: complete_employee.txt (line 1), incomplete_employee.txt (line 1), minimal_employee.txt (line 1).
Mục tiêu: thấy được UI chat + form fill + progress + confirm submit.
Phase 1: Hiểu “Hệ thống làm gì” từ UI (0.5 ngày)

Đọc page.tsx (line 1) để hiểu state UI: upload, messages, progress, formFields, confirm submit.
Đọc api.ts (line 1) để hiểu 2 call chính: uploadFile() và streamChatResponse() (SSE parser).
Mục tiêu: bạn trả lời được “frontend nhận event gì, cập nhật UI ra sao”.
Phase 2: API Contract & SSE (0.5 ngày)

Đọc main.py (line 1) theo thứ tự endpoint: /upload → /chat → /confirm-onboarding/{thread_id} → /state/{thread_id}.
Ghi lại schema event JSON mà backend emit và frontend consume theo AG-UI (RUN_*, STEP_*, TEXT_MESSAGE_CONTENT, STATE_SNAPSHOT/STATE_DELTA, TOOL_CALL_*, INTERRUPT).
Mục tiêu: tự vẽ được sequence từ “Upload” đến “Confirm”.
Phase 3: Core Logic Agent (1 ngày)

Đọc agent.py (line 1) (rule-based): ConversationState, _start_collection(), _continue_collection(), _fill_form_progressively().
Đọc parser.py (line 1) để hiểu parse file, detect missing, generate employee id.
Mục tiêu: bạn trace được state machine (initial → collecting → awaiting_confirmation).
Phase 4: Field Model & Validation (0.5 ngày)

Đọc field_config.py (line 1) để hiểu cấu hình field, required/optional, regex/validation_fn, prompt/example.
Thử thêm 1 field mới (chỉ local) và xem agent + UI phản ứng thế nào.
Mục tiêu: hiểu “thay đổi requirement” ảnh hưởng tới luồng ra sao.
Phase 5: LLM Mode (0.5–1 ngày)

Đọc agent_llm.py (line 1) để thấy khác biệt: validate/extract bằng LLM.
Đọc llm_agent.py (line 1) để hiểu: system prompt, response_format json, luồng generate question/summary/validate.
Mục tiêu: phân biệt rõ responsibility giữa “state machine” và “LLM helper”.
Phase 6: Submit & Mock Integration (0.25–0.5 ngày)

Đọc mock_api.py (line 1) và confirm flow trong main.py (line 180) (confirm endpoint).
Mục tiêu: bạn biết đâu là mock, đâu là điểm thay bằng API thật.
Phase 7: Tự tin refactor / mở rộng (ongoing)

Bài tập 1: wire progress UI theo `STEP_STARTED.metadata.progress` + `metadata.field_label` (set `conversationStage='collecting'`, set `currentFieldLabel`).
Bài tập 2: enable confirm theo `INTERRUPT` (approval) thay vì chỉ dựa vào “all fields filled”, và cân nhắc hiển thị `employee_id`.
Bài tập 3: bỏ hardcode confirm URL, dùng `NEXT_PUBLIC_API_URL`.
Bài tập 4: persist state (Redis) thay vì in-memory.

# Tài liệu kỹ thuật: AG-UI Multi-Turn Onboarding Assistant

## 1. Tổng quan
Dự án này là một **trợ lý onboarding nhân sự** có khả năng đọc dữ liệu từ file text, tự phát hiện thiếu thông tin và **hỏi bổ sung theo hội thoại nhiều lượt** (multi-turn). Sau khi đủ dữ liệu, hệ thống tự động điền form và cho phép xác nhận nộp onboarding.

Mục tiêu chính là **giảm ma sát khi onboarding**: không bắt người dùng tự điền lại toàn bộ, không từ chối file thiếu dữ liệu, mà hướng dẫn thu thập thiếu sót một cách tự nhiên.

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
    models/
      field_config.py
    utils/
      parser.py   # Parse file + generate ID
      mock_api.py # Mock submit

frontend/         # Next.js + React
  app/onboarding/ # Trang chính
  components/     # Chat, Form, Progress
  lib/api.ts      # API client (SSE)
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
`POST /chat` (SSE stream)
- Client gửi `thread_id`, `message`, `file_id`
- Agent trả về luồng sự kiện:
  - `text`: nội dung chat
  - `form_field`: cập nhật form
  - `progress`: tiến độ
  - `done`
  - (backend còn emit `ready_to_submit` khi form đã điền xong)

### 6.3 Confirm onboarding
`POST /confirm-onboarding/{thread_id}`
- Chỉ cho phép khi `stage` là `awaiting_confirmation` hoặc `complete`
- Nếu thiếu `employee_id` thì auto-generate
- Submit bằng mock API

## 7. Technical: Frontend ↔ Backend giao tiếp như thế nào
### 7.1 Contract tổng quan
Frontend gọi backend qua HTTP theo 3 phase:
1. **Upload file**: `POST /upload` để lấy `file_id`
2. **Chat + stream event**: `POST /chat` trả về **SSE stream** gồm nhiều event JSON để cập nhật UI realtime (chat/progress/form)
3. **Confirm submit**: `POST /confirm-onboarding/{thread_id}` khi user bấm xác nhận

Các tham số quan trọng:
- `thread_id`: định danh 1 phiên hội thoại + state machine ở backend. Frontend tạo 1 lần lúc load page (ví dụ `thread-${Date.now()}`).
- `file_id`: tham chiếu file đã upload, dùng để backend lấy `file_content` cho lần chat đầu tiên.

### 7.2 SSE stream (POST /chat)
Backend trả `text/event-stream` và mỗi event có dạng:
```text
data: {JSON}\\n\\n
```

Frontend đọc stream bằng `ReadableStream.getReader()`, buffer theo `\\n\\n`, parse JSON sau prefix `data: ` (xem `frontend/lib/api.ts`). Các event quan trọng trong onboarding flow:
- `text`: append vào khung chat
- `form_field`: cập nhật một input trong form (progressive fill)
- `progress`: hiển thị thanh tiến độ và “đang hỏi field nào”
- `done`: kết thúc một lượt xử lý message (không đồng nghĩa “onboarding đã submit”)
- `error`: hiển thị lỗi

Gợi ý mapping event → UI state (xem `frontend/app/onboarding/page.tsx`):
- Khi nhận `progress`: set `conversationStage='collecting'` và render `ProgressIndicator`
- Khi nhận `form_field`: set `formFields[field_name] = {label,value,filled:true}`
- Khi nhận `done`: set `conversationStage='complete'` và ẩn progress

### 7.3 Submit/Confirm (POST /confirm-onboarding/{thread_id})
Sau khi form đã được điền đủ, frontend bật nút `Confirm & Submit Onboarding` và gọi endpoint confirm để “submit” dữ liệu.
Kết quả trả về gồm `employee_id`, `confirmation_code`, `submitted_at` (mock) để UI hiển thị.
Lưu ý implementation hiện tại:
- API confirm trong UI đang gọi hardcode `http://localhost:8000/confirm-onboarding/...` (không dùng `NEXT_PUBLIC_API_URL`).
- Backend có event `ready_to_submit` nhưng frontend chưa parse/handle event type này; UI đang dựa vào “đã filled đủ các field hiển thị” để bật nút confirm.

## 8. Workflow và diagrams
### 8.1 Workflow end-to-end (high level)
```mermaid
flowchart TD
  A[User mở /onboarding] --> B[Upload .txt]
  B --> C[POST /upload -> file_id]
  C --> D[POST /chat (message='Xử lý file', file_id)]
  D --> E[Backend parse file_content]
  E --> F{Thiếu required fields?}
  F -- Không --> G[Emit form_field cho tất cả field]
  G --> H[Emit ready_to_submit]
  F -- Có --> I[Emit form_field cho field có sẵn]
  I --> J[Emit text + progress + hỏi field thiếu #1]
  J --> K[User trả lời trong chat]
  K --> L[POST /chat (message=user_input)]
  L --> M{Validate/Extract OK?}
  M -- Sai --> N[Emit text (error) + hỏi lại]
  M -- Đúng --> O[Emit form_field + progress + hỏi field tiếp theo]
  O --> P{Đã đủ tất cả required?}
  P -- Chưa --> K
  P -- Đủ --> Q[Emit form_field fill còn lại (silent)]
  Q --> H
  H --> R[User bấm Confirm]
  R --> S[POST /confirm-onboarding/{thread_id}]
  S --> T[Mock submit -> confirmation_code]
  T --> U[UI hiển thị Success]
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
  BE->>AG: process_message(thread_id, file_content)
  loop SSE events
    AG-->>BE: event {type:\"text\"|\"form_field\"|\"progress\"}
    BE-->>FE: data: {event}
    FE->>FE: Update chat/progress/form
  end
  BE-->>FE: data: {type:\"done\"}

  opt Missing fields flow
    U->>FE: Answer missing field
    FE->>BE: POST /chat {thread_id, message:user_input}
    BE->>AG: continue_collection(thread_id, user_input)
    loop SSE events
      AG-->>BE: event {type:\"text\"|\"form_field\"|\"progress\"}
      BE-->>FE: data: {event}
      FE->>FE: Update chat/progress/form
    end
    BE-->>FE: data: {type:\"done\"}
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
Ghi lại schema event JSON mà backend emit và frontend consume (text, progress, form_field, done, error, ready_to_submit).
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

Bài tập 1: đồng bộ ready_to_submit vào frontend (enable button theo event thay vì “all fields filled”).
Bài tập 2: bỏ hardcode confirm URL, dùng NEXT_PUBLIC_API_URL.
Bài tập 3: persist state (Redis) thay vì in-memory.
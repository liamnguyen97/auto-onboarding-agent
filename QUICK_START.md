# 🚀 Quick Start Guide

## Prerequisites

- Python 3.11+
- Node.js 18+
- npm or yarn

---

## 1️⃣ Setup Backend (Terminal 1)

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
source venv/bin/activate  # Mac/Linux
# OR
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Run server
python main.py
```

Backend will run at: **http://localhost:8000**

Test it: Open http://localhost:8000 - you should see:
```json
{
  "status": "healthy",
  "service": "AI Onboarding Assistant"
}
```

---

## 2️⃣ Setup Frontend (Terminal 2)

```bash
cd frontend

# Install dependencies
npm install

# Create .env.local file (IMPORTANT!)
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local

# Run dev server
npm run dev
```

Frontend will run at: **http://localhost:3000**

---

## 3️⃣ Test the Application

### Open the app:
Visit: **http://localhost:3000/onboarding**

### Test Scenario 1: Complete File
1. Upload `test_files/complete_employee.txt`
2. Agent should say: "✅ File đầy đủ!"
3. Form fills automatically
4. See success message

### Test Scenario 2: Missing Fields (Recommended!)
1. Upload `test_files/incomplete_employee.txt`
2. Agent detects missing fields (DOB, Phone, Employee ID)
3. Agent asks: "📅 Ngày sinh của bạn?"
4. You type: `20/05/1995`
5. Agent asks: "📱 Số điện thoại?"
6. You type: `0987654321`
7. Agent auto-generates Employee ID
8. Form fills progressively
9. Success! 🎉

### Test Scenario 3: Invalid Input
1. Upload `test_files/minimal_employee.txt`
2. Agent asks for DOB
3. Type invalid: `20-5-95`
4. Agent: "❌ Format phải là DD/MM/YYYY"
5. Type correct: `20/05/1995`
6. Agent: "✅ Đã lưu!"

---

## 🎯 What to Expect

### Flow Example:
```
Upload incomplete_employee.txt (6/9 fields)
↓
Agent: "Thiếu 3 thông tin: Ngày sinh, Số điện thoại, Employee ID"
↓
Agent: "📅 Ngày sinh?"
You: "20/05/1995"
↓
Agent: "✅ Đã lưu! Progress: 7/9"
Agent: "📱 Số điện thoại?"
You: "0987654321"
↓
Agent: "✅ Đã lưu! Progress: 8/9"
Agent: "🆔 Đã tự tạo Employee ID: EH2024TTM4567"
↓
Agent: "🎉 Hoàn tất! Điền form..."
↓
[Progressive filling animation]
↓
✅ Success message with confirmation code
```

---

## 🐛 Troubleshooting

### Backend Issues

**Port 8000 already in use:**
```bash
# Find and kill process
lsof -ti:8000 | xargs kill -9  # Mac/Linux
netstat -ano | findstr :8000   # Windows
```

**Import errors:**
```bash
# Make sure you're in virtual environment
which python  # Should show venv/bin/python

# Reinstall dependencies
pip install -r requirements.txt --force-reinstall
```

### Frontend Issues

**Module not found errors:**
```bash
# Clear and reinstall
rm -rf node_modules package-lock.json
npm install
```

**API connection failed:**
- Check backend is running at http://localhost:8000
- Check `.env.local` file exists with correct URL
- Try restarting both servers

### Common Mistakes

1. ❌ Forgot to activate virtual environment
   - ✅ Run: `source venv/bin/activate`

2. ❌ Forgot to create `.env.local`
   - ✅ Create file with: `NEXT_PUBLIC_API_URL=http://localhost:8000`

3. ❌ Wrong directory
   - ✅ Backend: `/Users/liam/AGUI-multi-turn/backend`
   - ✅ Frontend: `/Users/liam/AGUI-multi-turn/frontend`

---

## 📊 API Endpoints

### Backend API (http://localhost:8000)

- `GET /` - Health check
- `POST /upload` - Upload employee file
- `POST /chat` - Send message (SSE stream)
- `GET /state/{thread_id}` - Get conversation state
- `DELETE /state/{thread_id}` - Clear state
- `GET /files` - List uploaded files

### Test with curl:

```bash
# Health check
curl http://localhost:8000

# Upload file
curl -X POST http://localhost:8000/upload \
  -F "file=@test_files/complete_employee.txt"

# List files
curl http://localhost:8000/files
```

---

## 🎉 Success Indicators

✅ Backend running: http://localhost:8000 shows "healthy"
✅ Frontend running: http://localhost:3000/onboarding loads
✅ File upload works: File name appears with green checkmark
✅ Chat works: Agent responds to messages
✅ Validation works: Invalid date format gets rejected
✅ Form fills: Progressive animation shows fields filling
✅ Submission works: Confirmation code appears

---

## 🆘 Need Help?

1. Check both terminals for error messages
2. Verify Python version: `python --version` (need 3.11+)
3. Verify Node version: `node --version` (need 18+)
4. Check if ports 8000 and 3000 are available
5. Try restarting both servers

---

**Ready to test!** 🚀

Start with `test_files/incomplete_employee.txt` for the best demo of multi-turn conversation!

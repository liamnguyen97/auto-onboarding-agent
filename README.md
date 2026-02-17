# 🤖 AI Onboarding Assistant - Multi-Turn Data Collection

An intelligent onboarding assistant that can detect missing fields and collect data through natural conversation.

## 🎯 Features

- **Smart Missing Field Detection**: Automatically identifies incomplete data
- **Multi-Turn Conversation**: Collects missing information through chat
- **Real-time Validation**: Validates input format (dates, emails, phone numbers)
- **Progressive Form Filling**: Beautiful animation when filling the form
- **Skip Optional Fields**: Users can skip or let AI auto-generate

## 🏗️ Architecture

```
backend/          # FastAPI + CopilotKit Agent
  app/
    models/       # Field configuration & data models
    utils/        # Helper functions
    agent.py      # Multi-turn agent with state machine
  main.py         # FastAPI app & endpoints

frontend/         # Next.js + CopilotKit UI
  app/
    onboarding/   # Main onboarding page
  components/     # React components
```

## 🚀 Quick Start

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000/onboarding](http://localhost:3000/onboarding)

## 📋 Required Fields (9 total)

1. Full Name
2. Date of Birth (DD/MM/YYYY)
3. Email
4. Phone Number
5. Position
6. Department
7. Start Date (DD/MM/YYYY)
8. Manager Name (optional)
9. Employee ID (optional - auto-generated)

## 🎬 Example Flow

```
User uploads file with 7/9 fields
  ↓
Agent: "Missing DOB and Phone. Let me ask you!"
  ↓
Agent: "📅 Your date of birth? (DD/MM/YYYY)"
User: "15/03/1990"
  ↓
Agent: "✓ Saved! 📱 Phone number?"
User: "0912345678"
  ↓
Agent: "🎉 Complete! Now filling form..."
  ↓
Progressive form filling animation
  ↓
User confirms → Submit!
```

## 🧪 Test Scenarios

See `AG-UI_Multi-Turn_Collection_Implementation.md` for 5 detailed test cases.

## 📚 Tech Stack

- **Backend**: FastAPI, CopilotKit, Python 3.11+
- **Frontend**: Next.js 14, React 18, TypeScript, TailwindCSS
- **State Management**: Redis (production) / In-memory (dev)

## 📄 License

MIT

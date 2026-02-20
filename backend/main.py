"""FastAPI Backend for Multi-Turn Onboarding Agent"""

import uuid
import os
from typing import Optional
from fastapi import FastAPI, UploadFile, File, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import agents
from app.agent import MultiTurnOnboardingAgent
from app.agent_llm import MultiTurnOnboardingAgentLLM
from app.models.agui_events import EventBuilder

# Initialize FastAPI app
app = FastAPI(
    title="AI Onboarding Assistant API",
    description="Multi-turn data collection agent for employee onboarding",
    version="1.0.0",
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"http://localhost:\d+",  # Allow all localhost ports
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize agent based on mode
AGENT_MODE = os.getenv("AGENT_MODE", "llm")  # Default to LLM mode

if AGENT_MODE == "llm":
    print("🤖 Using LLM-powered agent (OpenAI)")
    try:
        agent = MultiTurnOnboardingAgentLLM()
    except ValueError as e:
        print(f"⚠️ LLM agent failed: {e}")
        print("📋 Falling back to basic agent")
        agent = MultiTurnOnboardingAgent()
else:
    print("📋 Using basic rule-based agent")
    agent = MultiTurnOnboardingAgent()

# In-memory storage for uploaded files
uploaded_files = {}


# Request/Response Models
class ChatMessageRequest(BaseModel):
    thread_id: str
    message: str
    file_id: Optional[str] = None


class StateResponse(BaseModel):
    thread_id: str
    state: dict


# Endpoints
@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "AI Onboarding Assistant",
        "version": "1.0.0",
    }


@app.post("/upload")
async def upload_file(file: UploadFile = File(...)):
    """
    Upload employee information file.

    Args:
        file: Text file containing employee information

    Returns:
        dict: File ID and metadata
    """
    # Validate file type
    if not file.filename.endswith((".txt", ".text")):
        raise HTTPException(status_code=400, detail="Only .txt files are supported")

    # Read file content
    content = await file.read()
    file_content = content.decode("utf-8")

    # Generate file ID
    file_id = str(uuid.uuid4())

    # Store file
    uploaded_files[file_id] = {
        "id": file_id,
        "filename": file.filename,
        "content": file_content,
        "size": len(file_content),
    }

    return {
        "success": True,
        "file_id": file_id,
        "filename": file.filename,
        "size": len(file_content),
    }


@app.post("/chat")
async def chat(request: ChatMessageRequest):
    """
    Process chat message with agent using Server-Sent Events.

    Args:
        request: Chat message request with thread_id and message

    Returns:
        StreamingResponse: SSE stream of agent events
    """
    thread_id = request.thread_id
    message = request.message
    file_id = request.file_id

    # Generate run_id for this request
    run_id = str(uuid.uuid4())

    # Get file content if file_id provided
    file_content = None
    if file_id and file_id in uploaded_files:
        file_content = uploaded_files[file_id]["content"]

    async def event_stream():
        """Generate SSE events from agent"""
        try:
            # Emit RUN_STARTED
            event_builder = EventBuilder(run_id=run_id, thread_id=thread_id)
            run_started = event_builder.run_started(
                metadata={"has_file": file_content is not None}
            )
            yield f"data: {json.dumps(run_started, ensure_ascii=False)}\n\n"

            # Process message with agent
            async for event in agent.process_message(
                thread_id=thread_id,
                message=message,
                file_content=file_content,
                run_id=run_id,
            ):
                # Format as SSE
                event_data = json.dumps(event, ensure_ascii=False)
                yield f"data: {event_data}\n\n"

            # Emit RUN_FINISHED
            event_builder = EventBuilder(run_id=run_id, thread_id=thread_id)
            run_finished = event_builder.run_finished(metadata={})
            yield f"data: {json.dumps(run_finished, ensure_ascii=False)}\n\n"

        except Exception as e:
            # Send RUN_ERROR event
            event_builder = EventBuilder(run_id=run_id, thread_id=thread_id)
            run_error = event_builder.run_error(
                error=str(e), error_type=type(e).__name__, recoverable=False
            )
            yield f"data: {json.dumps(run_error, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/state/{thread_id}")
async def get_state(thread_id: str):
    """
    Get current conversation state.

    Args:
        thread_id: Unique conversation thread ID

    Returns:
        StateResponse: Current state
    """
    state = agent.get_state(thread_id)
    return StateResponse(thread_id=thread_id, state=state)


@app.delete("/state/{thread_id}")
async def clear_state(thread_id: str):
    """
    Clear conversation state (useful for testing).

    Args:
        thread_id: Unique conversation thread ID

    Returns:
        dict: Success message
    """
    agent.clear_state(thread_id)
    return {"success": True, "message": f"State cleared for thread {thread_id}"}


@app.get("/files")
async def list_files():
    """List all uploaded files (for debugging)"""
    return {
        "count": len(uploaded_files),
        "files": [
            {
                "id": f["id"],
                "filename": f["filename"],
                "size": f["size"],
            }
            for f in uploaded_files.values()
        ],
    }


@app.post("/confirm-onboarding/{thread_id}")
async def confirm_onboarding(thread_id: str):
    """
    Submit onboarding after user confirms.

    Args:
        thread_id: Thread ID to submit

    Returns:
        dict: Submission result
    """
    from app.utils.mock_api import submit_onboarding, get_confirmation
    from app.utils.parser import generate_employee_id

    # Get state directly from agent
    if thread_id not in agent.states:
        raise HTTPException(status_code=404, detail="Thread not found")

    state = agent.states[thread_id]

    # Debug logging
    print(f"Thread {thread_id} stage: {state.stage}")
    print(f"Employee data keys: {state.employee_data.keys()}")

    # Accept both "awaiting_confirmation" and "complete" stages
    if state.stage not in ["awaiting_confirmation", "complete"]:
        raise HTTPException(
            status_code=400,
            detail=f"Onboarding not ready for confirmation. Current stage: {state.stage}",
        )

    employee_data = state.employee_data

    # Generate employee ID if not exists
    if "employee_id" not in employee_data or not employee_data["employee_id"]:
        employee_data["employee_id"] = generate_employee_id(
            employee_data.get("full_name", "Unknown"),
            employee_data.get("start_date", "01/01/2024"),
        )

    # Submit
    employee_id = employee_data["employee_id"]
    result = submit_onboarding(employee_id, employee_data)

    if result.get("success"):
        confirmation = get_confirmation(result["confirmation_id"])

        # Cleanup state
        agent.clear_state(thread_id)

        return {
            "success": True,
            "employee_id": employee_id,
            "confirmation_code": confirmation["code"],
            "submitted_at": confirmation["created_at"],
        }

    raise HTTPException(status_code=500, detail="Submission failed")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

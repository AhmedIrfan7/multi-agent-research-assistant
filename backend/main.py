from __future__ import annotations

import asyncio
import logging
import sys
import traceback
from contextlib import asynccontextmanager

import json

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from backend.config import settings
from backend.conversation import ConversationManager, ConversationTurn

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

manager: ConversationManager | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global manager
    errors = settings.validate()
    if errors:
        for err in errors:
            logger.error("Config error: %s", err)
        logger.error(
            "Please create a .env file in the project root. "
            "See .env.example for required keys."
        )
        sys.exit(1)

    logger.info("Initializing conversation manager and compiling research graph...")
    manager = ConversationManager()
    logger.info("Server is ready to accept requests.")
    yield
    logger.info("Shutting down.")


app = FastAPI(
    title="Research Assistant",
    description="Multi-agent business research assistant powered by LangGraph",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(
        "Unhandled exception on %s %s: %s",
        request.method,
        request.url.path,
        traceback.format_exc(),
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again."},
    )


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000)
    thread_id: str | None = None
    is_clarification_response: bool = False


class ChatResponse(BaseModel):
    thread_id: str
    response: str = ""
    needs_clarification: bool = False
    clarification_question: str = ""
    agent_trace: list[str] = []
    error: str = ""


class HistoryTurn(BaseModel):
    role: str
    content: str
    agent: str = ""
    is_clarification_request: bool = False


class HistoryResponse(BaseModel):
    thread_id: str
    turns: list[HistoryTurn]


class HealthResponse(BaseModel):
    status: str
    version: str


@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    return HealthResponse(status="healthy", version="1.0.0")


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    if manager is None:
        raise HTTPException(status_code=503, detail="Server is still initializing")

    message = request.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    logger.info(
        "Chat request: thread=%s, clarification=%s, message_length=%d",
        request.thread_id or "new",
        request.is_clarification_response,
        len(message),
    )

    try:
        result = await asyncio.wait_for(
            asyncio.get_event_loop().run_in_executor(
                None,
                lambda: manager.chat(
                    message=message,
                    thread_id=request.thread_id,
                    is_clarification_response=request.is_clarification_response,
                ),
            ),
            timeout=120.0,
        )
    except asyncio.TimeoutError:
        logger.error("Chat request timed out after 120 seconds")
        raise HTTPException(
            status_code=504,
            detail="The request took too long to process. Please try a simpler query.",
        )

    if result.error:
        logger.error("Chat error: %s", result.error)

    return ChatResponse(
        thread_id=result.thread_id,
        response=result.response,
        needs_clarification=result.needs_clarification,
        clarification_question=result.clarification_question,
        agent_trace=result.agent_trace,
        error=result.error,
    )


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    if manager is None:
        raise HTTPException(status_code=503, detail="Server is still initializing")

    message = request.message.strip()
    if not message:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    logger.info(
        "Stream request: thread=%s, clarification=%s",
        request.thread_id or "new",
        request.is_clarification_response,
    )

    def event_generator():
        for event in manager.chat_stream(
            message=message,
            thread_id=request.thread_id,
            is_clarification_response=request.is_clarification_response,
        ):
            event_type = event.get("type", "unknown")
            yield f"event: {event_type}\ndata: {json.dumps(event)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/history/{thread_id}", response_model=HistoryResponse)
async def get_history(thread_id: str):
    if manager is None:
        raise HTTPException(status_code=503, detail="Server is still initializing")

    turns = manager.get_history(thread_id)
    return HistoryResponse(
        thread_id=thread_id,
        turns=[
            HistoryTurn(
                role=t.role,
                content=t.content,
                agent=t.agent,
                is_clarification_request=t.is_clarification_request,
            )
            for t in turns
        ],
    )

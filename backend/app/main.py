"""
F1 Chatbot API - Main Application Entrypoint
Provides REST endpoints for system health and conversational AI using Gemini.
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.app.services.gemini_service import gemini_service

# Initialize FastAPI application
app = FastAPI(
    title="F1 Chatbot API",
    description="Backend API for the F1 AI Chatbot powered by Google Gemini",
    version="1.0.0",
)

# Configure CORS middleware for local frontend origins
ALLOWED_ORIGINS = [
    "http://127.0.0.1:5500",
    "http://localhost:5500",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


# Pydantic Schemas for Request and Response validation
class ChatRequest(BaseModel):
    """
    Schema representing the incoming user chat message.
    """
    message: str = Field(
        ...,
        description="The user's question or message about Formula 1",
        examples=["Explain what Formula 1 DRS is in simple terms."]
    )


class ChatResponse(BaseModel):
    """
    Schema representing the assistant's reply.
    """
    reply: str = Field(
        ...,
        description="The AI response from the F1 expert assistant"
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health", summary="Health Check")
def health_check():
    """
    Check the operational status of the API server.
    Returns:
        dict: Basic health status and application title.
    """
    return {"status": "healthy", "application": "F1 Chatbot API"}


@app.post("/api/chat", response_model=ChatResponse, summary="Chat with F1 Assistant")
def chat(request: ChatRequest) -> ChatResponse:
    """
    Processes a chat query about Formula 1 and returns Gemini's expert analysis.

    Note: This is defined as a synchronous function (`def`) so FastAPI runs it
    in an external threadpool worker, avoiding blocking the main event loop
    during synchronous Gemini SDK network calls.
    """
    # 1. Validate that the incoming message is not empty or just whitespace
    if not request.message or not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty. Please ask a Formula 1 question."
        )

    # 2. Query Gemini through our service and handle potential errors
    try:
        reply_text = gemini_service.generate_response(request.message)
        return ChatResponse(reply=reply_text)

    except ValueError:
        # Configuration or missing API key -> HTTP 503 Service Unavailable
        raise HTTPException(
            status_code=503,
            detail="The Gemini service is not configured correctly. Please check server configuration."
        )
    except RuntimeError:
        # Gemini service or upstream connection failure -> HTTP 502 Bad Gateway
        raise HTTPException(
            status_code=502,
            detail="The Gemini AI service is temporarily unavailable. Please try again shortly."
        )
    except Exception:
        # Fallback for unexpected exceptions -> HTTP 500 Internal Server Error
        raise HTTPException(
            status_code=500,
            detail="An internal server error occurred while processing your request."
        )

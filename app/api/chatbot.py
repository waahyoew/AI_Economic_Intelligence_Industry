from fastapi import APIRouter, HTTPException
from typing import Dict, Any

from app.schemas.base import ResponseModel
from app.schemas.domain import ChatRequest, ChatResponse
from app.services.rag.chatbot_service import ChatbotService

router = APIRouter()
chatbot_service = ChatbotService()

@router.post("/ask", response_model=ResponseModel[ChatResponse])
async def ask_chatbot(request: ChatRequest):
    question = request.question
    
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty")
        
    try:
        # Generate response using RAG Chatbot Service
        answer = await chatbot_service.ask(question)
        
        return ResponseModel(data=ChatResponse(answer=answer))
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

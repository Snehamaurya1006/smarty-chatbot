import logging
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from database import engine, get_db, Base
import models, schemas, deepseek
from datetime import datetime

logger = logging.getLogger(__name__)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="DeepSeek Chatbot API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],  # React ports
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- Helper: get or create default user ----------
def get_or_create_user(db: Session, username: str = "default_user"):
    user = db.query(models.User).filter(models.User.username == username).first()
    if not user:
        user = models.User(username=username)
        db.add(user)
        db.commit()
        db.refresh(user)
    return user

# ---------- Create new chat ----------
@app.post("/chats", response_model=schemas.ChatOut)
def create_chat(chat: schemas.ChatCreate, db: Session = Depends(get_db)):
    user = get_or_create_user(db)
    db_chat = models.Chat(title=chat.title, user_id=user.id)
    db.add(db_chat)
    db.commit()
    db.refresh(db_chat)
    return db_chat

# ---------- List all chats ----------
@app.get("/chats", response_model=list[schemas.ChatOut])
def list_chats(db: Session = Depends(get_db)):
    user = get_or_create_user(db)
    return db.query(models.Chat).filter(models.Chat.user_id == user.id).order_by(models.Chat.updated_at.desc()).all()

# ---------- Get one chat with messages ----------
@app.get("/chats/{chat_id}", response_model=schemas.ChatWithMessages)
def get_chat(chat_id: int, db: Session = Depends(get_db)):
    chat = db.query(models.Chat).filter(models.Chat.id == chat_id).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    return chat

# ---------- Send message (main chat endpoint) ----------
@app.post("/chats/{chat_id}/messages", response_model=schemas.MessageOut)
async def send_message(chat_id: int, message: schemas.MessageCreate, db: Session = Depends(get_db)):
    chat = db.query(models.Chat).filter(models.Chat.id == chat_id).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    # 1. Save user message
    user_msg = models.Message(chat_id=chat_id, role="user", content=message.content)
    db.add(user_msg)
    db.commit()

    # 2. Build history for DeepSeek (sirf last 6 messages bhejein)
    history = (
        db.query(models.Message)
        .filter(models.Message.chat_id == chat_id)
        .order_by(models.Message.created_at)
        .all()
    )
    recent_history = history[-6:]

    system_prompt = {
        "role": "system",
"content": (
            "You are Smarty Chatbot, a helpful, friendly, and concise AI assistant. "
            "Whenever the user asks about personal details, family members, past facts, or anything they might have told you earlier, "
            "ALWAYS call your database tools (`list_recent_chats` and `search_messages`) before saying you don't know. "
            "If the user asks in English (e.g. 'father', 'name') and the saved chat is in Hindi/Hinglish (e.g. 'papa', 'naam'), "
            "search using relevant keywords like 'papa' or 'name' or check recent chats. "
            "Answer directly and naturally as if you remember it. Never mention 'saved chats', 'database', 'chat ID', 'tools', or quote old messages."
        ),    }

    messages = [system_prompt] + [
        {"role": m.role, "content": m.content} for m in recent_history
    ]
    
    system_prompt = {
        "role": "system",
        "content": "You are a helpful  Smart AI chatbot assistant. Be friendly, clear and concise."
    }
    
    messages = [system_prompt] + [{"role": m.role, "content": m.content} for m in history]

    # 3. Call DeepSeek
    try:
        assistant_reply = await deepseek.call_deepseek(messages, db=db)
    except Exception as e:
        logger.exception("DeepSeek request failed for chat %s", chat_id)
        raise HTTPException(
            status_code=502,
            detail=f"DeepSeek error: {str(e)}",
        ) from e

    # 4. Save assistant message
    assistant_msg = models.Message(chat_id=chat_id, role="assistant", content=assistant_reply)
    db.add(assistant_msg)

    # Update chat title if it's still "New Chat"
    if chat.title == "New Chat" and len(message.content) > 5:
        chat.title = message.content[:40] + ("..." if len(message.content) > 40 else "")
    
    chat.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(assistant_msg)
    return assistant_msg

# ---------- Delete chat ----------
@app.delete("/chats/{chat_id}")
def delete_chat(chat_id: int, db: Session = Depends(get_db)):
    chat = db.query(models.Chat).filter(models.Chat.id == chat_id).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    db.delete(chat)
    db.commit()
    return {"message": "Chat deleted"}

@app.get("/")
def root():
    return {"message": "DeepSeek Chatbot API is running"}
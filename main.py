import logging
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from database import engine, get_db, Base
import models, schemas, deepseek
from datetime import datetime
# UPLOAD_DIR
import os
import uuid

from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Form
from ocr_utils import extract_text_from_image

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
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
async def send_message(
    chat_id: int,
    content: str = Form(default=""),
    image: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    chat = db.query(models.Chat).filter(models.Chat.id == chat_id).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")

    user_text = (content or "").strip()
    extracted_text = ""
    if image is not None:
        if not image.content_type or not image.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="Only image files are allowed")

        image_bytes = await image.read()
        ext = os.path.splitext(image.filename or "image.png")[1] or ".png"
        with open(os.path.join(UPLOAD_DIR, f"{uuid.uuid4().hex}{ext}"), "wb") as f:
            f.write(image_bytes)

        extracted_text = extract_text_from_image(image_bytes)
    if not user_text and not extracted_text:
        raise HTTPException(status_code=400, detail="Message or readable image text is required")

    final_content = (
        f"{user_text or 'Answer based on this image.'}\n\n[Extracted text from image]:\n{extracted_text}"
        if extracted_text
        else user_text
    )

    user_msg = models.Message(chat_id=chat_id, role="user", content=final_content)
    db.add(user_msg)
    db.commit()

    # 2. Build history for DeepSeek (sirf last 6 messages bhejein)
    history = (
        db.query(models.Message)
        .filter(models.Message.chat_id == chat_id)
        .order_by(models.Message.created_at)
        .all()
    )

    system_prompt = {
        "role": "system",
        "content": "You are a helpful  Smart AI chatbot assistant. Be friendly, clear and concise."
    }
    
    messages = [system_prompt] + [{"role": m.role, "content": m.content} for m in history]

    # 3. Call DeepSeek
    try:
        assistant_reply = await deepseek.call_deepseek(messages)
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
    if chat.title == "New Chat" and len(final_content) > 5:
        chat.title = final_content[:40] + ("..." if len(final_content) > 40 else "")
    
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
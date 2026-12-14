import json
import os
import httpx
from dotenv import load_dotenv
from sqlalchemy.orm import Session
import models

load_dotenv()

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY")
BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com")

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_recent_chats",
            "description": "Get recent chat titles and IDs from the database.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of recent chats to return (max 20)",
                        "default": 10,
                    }
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_messages",
            "description": "Search saved messages in the database by keyword.",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {
                        "type": "string",
                        "description": "Keyword to search in message content",
                    }
                },
                "required": ["keyword"],
            },
        },
    },
]


def execute_db_tool(tool_name: str, arguments_json: str, db: Session | None) -> str:
    if db is None:
        return json.dumps({"error": "Database session not available"})

    args = json.loads(arguments_json or "{}")

    if tool_name == "list_recent_chats":
        limit = max(1, min(int(args.get("limit", 10)), 20))
        chats = (
            db.query(models.Chat)
            .order_by(models.Chat.updated_at.desc())
            .limit(limit)
            .all()
        )
        return json.dumps(
            {"chats": [{"id": c.id, "title": c.title} for c in chats]}
        )

    if tool_name == "search_messages":
        keyword = (args.get("keyword") or "").strip()
        if not keyword:
            return json.dumps({"messages": []})
        rows = (
            db.query(models.Message)
            .filter(models.Message.content.ilike(f"%{keyword}%"))
            .order_by(models.Message.created_at.desc())
            .limit(10)
            .all()
        )
        return json.dumps(
            {
                "messages": [
                    {
                        "id": m.id,
                        "chat_id": m.chat_id,
                        "role": m.role,
                        "content": m.content[:250],
                    }
                    for m in rows
                ]
            }
        )

    return json.dumps({"error": f"Unknown tool: {tool_name}"})


async def call_deepseek(
    messages: list,
    model: str = "deepseek-chat",
    db: Session | None = None,
    max_tokens: int = 1000,
):
    if not DEEPSEEK_API_KEY:
        raise ValueError("DEEPSEEK_API_KEY is missing in .env")

    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }

    # Avoid mutating caller's list directly
    conversation = list(messages)

    payload = {
        "model": model,
        "messages": conversation,
        "max_tokens": max_tokens,
        "stream": False,
        "temperature": 0.7,
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{BASE_URL}/chat/completions",
            headers=headers,
            json=payload,
        )
    response.raise_for_status()
    return response.json()["choices"][0]["message"].get("content") or ""
  
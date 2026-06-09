from fastapi import BackgroundTasks, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from mcp_server.agent_runner import run_agent
from dotenv import load_dotenv
import os
from mcp_server.context import tone_var, emoji_style_var, post_length_var, include_hashtags_var, web_search_var
from mcp_server.agents.whatsapp_orchestrator import handle_whatsapp_message
from mcp_server.tools.linkedin_poster import get_linkedin_profile_url
from mcp_server.whatsapp_sender import send_whatsapp_message
from mcp_server.whatsapp_store import init_db
from urllib.parse import parse_qs
from xml.sax.saxutils import escape
import time
load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()


def split_whatsapp_reply(reply: str, limit: int = 1200) -> list[str]:
    if len(reply) <= limit:
        return [reply]

    parts = []
    remaining = reply
    while len(remaining) > limit:
        split_at = remaining.rfind("\n\n", 0, limit)
        if split_at < limit // 2:
            split_at = remaining.rfind("\n", 0, limit)
        if split_at < limit // 2:
            split_at = limit
        parts.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    if remaining:
        parts.append(remaining)
    return parts


def send_long_whatsapp_reply(to_number: str, from_number: str, parts: list[str]):
    for index, part in enumerate(parts, 1):
        prefix = f"Part {index}/{len(parts)}\n" if len(parts) > 1 else ""
        ok = send_whatsapp_message(to_number, prefix + part, from_number=from_number)
        if not ok:
            print(f"WARNING: Failed to send WhatsApp reply part {index}/{len(parts)}.")
        if index < len(parts):
            time.sleep(2)

@app.post("/generate_and_post")
async def generate_and_post(request: Request):
    data = await request.json()
    user_prompt = data.get("user_prompt")
    if not user_prompt:
        return {"status": "failed", "message": "Missing prompt input"}
    
    tone_var.set(data.get("tone", "Professional"))
    emoji_style_var.set(data.get("emoji_style", "Standard"))
    post_length_var.set(data.get("post_length", "Medium"))
    include_hashtags_var.set(data.get("include_hashtags", "Yes"))
    web_search_var.set(data.get("web_search", False))
    
    try:
        result = run_agent(user_prompt)
        if "fail" in result.lower() or "unable" in result.lower() or "error" in result.lower():
            return {"status": "failed", "message": result}
        profile_url = os.getenv("LINKEDIN_PROFILE_URL", "").strip()
        if not profile_url:
            access_token = os.getenv("LINKEDIN_ACCESS_TOKEN", "").strip()
            profile_url = get_linkedin_profile_url(access_token) if access_token else ""
        return {"status": "success", "url": profile_url or "https://www.linkedin.com/feed/"}
    except Exception as e:
        return {"status": "failed", "message": str(e)}


@app.post("/whatsapp/local_test")
async def whatsapp_local_test(request: Request):
    data = await request.json()
    phone_number = data.get("from", "local-user")
    message = data.get("message", "")
    if not message:
        return {"status": "failed", "message": "Missing message"}

    reply = handle_whatsapp_message(phone_number, message)
    return {"status": "success", "reply": reply}


@app.post("/whatsapp/webhook")
async def whatsapp_webhook(request: Request, background_tasks: BackgroundTasks):
    raw_body = (await request.body()).decode("utf-8")
    form = parse_qs(raw_body)
    phone_number = form.get("From", [""])[0]
    twilio_to_number = form.get("To", [""])[0]
    message = form.get("Body", [""])[0]

    if not phone_number or not message:
        reply = "Missing WhatsApp sender or message body."
    else:
        reply = handle_whatsapp_message(phone_number, message)

    parts = split_whatsapp_reply(reply)
    print(
        f"WhatsApp webhook from={phone_number} message={message!r} "
        f"reply_chars={len(reply)} parts={len(parts)}"
    )
    if len(parts) > 1:
        background_tasks.add_task(
            send_long_whatsapp_reply,
            phone_number,
            twilio_to_number,
            parts,
        )
        messages = "    <Message>Draft is ready. Sending it in parts now.</Message>"
    else:
        messages = f"    <Message>{escape(parts[0])}</Message>"

    twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
{messages}
</Response>"""
    return Response(content=twiml, media_type="application/xml")

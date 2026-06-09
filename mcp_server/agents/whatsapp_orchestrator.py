import os
from contextlib import contextmanager

from mcp_server.agents.post_writer_agent import run_post_writer
from mcp_server.context import (
    emoji_style_var,
    include_hashtags_var,
    post_length_var,
    tone_var,
    web_search_var,
)
from mcp_server.tools.linkedin_poster import publish_to_linkedin
from mcp_server.whatsapp_store import (
    clear_draft,
    get_draft,
    get_or_create_user,
    save_draft,
    update_user,
)


SETUP_STEPS = [
    ("gemini_api_key", "Send your Gemini API key."),
    ("tavily_api_key", "Send your Tavily API key for web search."),
    ("linkedin_access_token", "Send your LinkedIn access token."),
    ("linkedin_urn", "Send your LinkedIn URN, for example urn:li:person:XXXXXXXX."),
]

STYLE_STATES = {
    "waiting_for_tone",
    "waiting_for_hashtags",
    "waiting_for_web_search",
    "waiting_for_emoji_style",
}

TONE_OPTIONS = {
    "1": "Professional",
    "2": "Educational/Informative",
    "3": "Casual/Conversational",
    "4": "Storytelling",
}
YES_NO_OPTIONS = {
    "1": "Yes",
    "2": "No",
}
EMOJI_OPTIONS = {
    "1": "Standard",
    "2": "Sparingly",
    "3": "None",
}


@contextmanager
def user_env(user: dict):
    keys = {
        "LLM_PROVIDER": user.get("llm_provider") or "gemini",
        "GEMINI_API_KEY": user.get("gemini_api_key") or "",
        "OPENAI_API_KEY": user.get("openai_api_key") or "",
        "TAVILY_API_KEY": user.get("tavily_api_key") or "",
    }
    previous = {key: os.environ.get(key) for key in keys}
    os.environ.update(keys)
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def classify_intent(message: str) -> str:
    text = message.strip().lower()
    if text in {"setup", "start setup", "configure"}:
        return "setup"
    if text in {"accept", "approve", "yes", "post", "publish"}:
        return "accept"
    if text in {"reject", "cancel", "clear", "discard", "no"}:
        return "reject"
    if text in {"status", "help"}:
        return "status"
    if text.startswith("send post"):
        return "send_post"
    return "unknown"


def extract_post_prompt(message: str) -> str:
    text = message.strip()
    lowered = text.lower()
    if lowered.startswith("send post"):
        prompt = text[len("send post"):].strip(" :-")
        if prompt.lower().startswith("about "):
            prompt = prompt[6:].strip()
        return prompt
    return text


def missing_setup_fields(user: dict) -> list[str]:
    required = [
        "gemini_api_key",
        "tavily_api_key",
        "linkedin_access_token",
        "linkedin_urn",
    ]
    return [field for field in required if not (user.get(field) or "").strip()]


def next_setup_question(user: dict) -> str:
    missing = missing_setup_fields(user)
    if not missing:
        update_user(user["phone_number"], setup_state="idle")
        return "Setup is complete. Send: send post about your topic"

    next_field = missing[0]
    update_user(user["phone_number"], setup_state=f"waiting_for_{next_field}")
    return dict(SETUP_STEPS)[next_field]


def handle_setup_answer(user: dict, message: str) -> str:
    state = user.get("setup_state") or "idle"
    if not state.startswith("waiting_for_"):
        update_user(user["phone_number"], setup_state="waiting_for_gemini_api_key")
        return "Let's set up your account. Send your Gemini API key."

    field = state.removeprefix("waiting_for_")
    allowed = {name for name, _ in SETUP_STEPS}
    if field not in allowed:
        update_user(user["phone_number"], setup_state="idle")
        return "Setup state was unclear. Send setup to start again."

    update_user(user["phone_number"], **{field: message.strip()})
    refreshed = get_or_create_user(user["phone_number"])
    return next_setup_question(refreshed)


def tone_question() -> str:
    return (
        "Choose tone:\n"
        "1. Professional\n"
        "2. Educational/Informative\n"
        "3. Casual/Conversational\n"
        "4. Storytelling"
    )


def hashtags_question() -> str:
    return "Include hashtags?\n1. Yes\n2. No"


def web_search_question() -> str:
    return "Enable web search with Tavily?\n1. Yes\n2. No"


def emoji_question() -> str:
    return "Choose emoji style:\n1. Standard\n2. Sparingly\n3. None"


def normalize_option(message: str) -> str:
    return message.strip().lower().replace(".", "")


def parse_numbered_choice(message: str, options: dict[str, str]) -> str | None:
    text = normalize_option(message)
    if text in options:
        return options[text]
    for value in options.values():
        if text == value.lower():
            return value
    return None


def handle_style_answer(user: dict, message: str) -> str:
    state = user.get("setup_state") or "idle"
    phone = user["phone_number"]

    if state == "waiting_for_tone":
        tone = parse_numbered_choice(message, TONE_OPTIONS)
        if not tone:
            return tone_question()
        update_user(phone, draft_tone=tone, setup_state="waiting_for_hashtags")
        return hashtags_question()

    if state == "waiting_for_hashtags":
        include_hashtags = parse_numbered_choice(message, YES_NO_OPTIONS)
        if not include_hashtags:
            return hashtags_question()
        update_user(
            phone,
            draft_include_hashtags=include_hashtags,
            setup_state="waiting_for_web_search",
        )
        return web_search_question()

    if state == "waiting_for_web_search":
        web_search = parse_numbered_choice(message, YES_NO_OPTIONS)
        if not web_search:
            return web_search_question()
        update_user(
            phone,
            draft_web_search=1 if web_search == "Yes" else 0,
            setup_state="waiting_for_emoji_style",
        )
        return emoji_question()

    if state == "waiting_for_emoji_style":
        emoji_style = parse_numbered_choice(message, EMOJI_OPTIONS)
        if not emoji_style:
            return emoji_question()
        update_user(phone, draft_emoji_style=emoji_style, setup_state="idle")
        refreshed = get_or_create_user(phone)
        prompt = (refreshed.get("pending_prompt") or "").strip()
        if not prompt:
            return "Post topic was lost. Send: send post about your topic"
        return generate_draft(refreshed, prompt)

    return "Style setup was unclear. Send: send post about your topic"


def generate_draft(user: dict, prompt: str) -> str:
    tone_var.set(user.get("draft_tone") or "Professional")
    emoji_style_var.set(user.get("draft_emoji_style") or "Standard")
    post_length_var.set("Medium")
    include_hashtags_var.set(user.get("draft_include_hashtags") or "Yes")
    web_search_var.set(bool(user.get("draft_web_search", 1)))

    with user_env(user):
        draft = run_post_writer(prompt)
    save_draft(user["phone_number"], prompt, draft)
    return (
        "Draft generated:\n\n"
        f"{draft}\n\n"
        "Reply accept to publish it to LinkedIn, or reject to clear it."
    )


def publish_draft(user: dict) -> str:
    draft = get_draft(user["phone_number"])
    if not draft:
        return "No pending draft found. Send: send post about your topic"

    result = publish_to_linkedin(
        draft["draft_text"],
        access_token=user.get("linkedin_access_token", ""),
        urn=user.get("linkedin_urn", ""),
        profile_url=user.get("linkedin_profile_url", ""),
    )
    clear_draft(user["phone_number"])
    return result


def describe_status(user: dict) -> str:
    missing = missing_setup_fields(user)
    draft = get_draft(user["phone_number"])
    if missing:
        readable = ", ".join(field.replace("_", " ") for field in missing)
        return f"Setup is incomplete. Missing: {readable}. Send setup to continue."
    if draft:
        return (
            "You have a draft waiting:\n\n"
            f"{draft['draft_text']}\n\n"
            "Reply accept to publish, or reject to clear it."
        )
    return "Ready. Send: send post about your topic"


def handle_whatsapp_message(phone_number: str, message: str) -> str:
    user = get_or_create_user(phone_number)
    text = message.strip()

    if (user.get("setup_state") or "idle").startswith("waiting_for_"):
        if user.get("setup_state") in STYLE_STATES:
            return handle_style_answer(user, text)
        return handle_setup_answer(user, text)

    intent = classify_intent(text)

    if intent == "setup":
        return handle_setup_answer(user, text)
    if intent == "status":
        return describe_status(user)
    if intent == "reject":
        clear_draft(phone_number)
        return "Draft cleared."
    if intent == "accept":
        return publish_draft(user)
    if intent == "send_post":
        missing = missing_setup_fields(user)
        if missing:
            return "Setup is incomplete. Send setup first."
        prompt = extract_post_prompt(text)
        if not prompt:
            return "Please include the topic, for example: send post about latest AI agents"
        update_user(
            phone_number,
            pending_prompt=prompt,
            setup_state="waiting_for_tone",
            draft_tone="Professional",
            draft_include_hashtags="Yes",
            draft_web_search=1,
            draft_emoji_style="Standard",
        )
        return tone_question()

    return "I can help with: setup, send post about <topic>, accept, reject, or status."

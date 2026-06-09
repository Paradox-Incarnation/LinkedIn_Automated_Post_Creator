from dotenv import load_dotenv
import os

base_dir = os.path.dirname(os.path.abspath(__file__))
env_path = os.path.abspath(os.path.join(base_dir, "..", "..", ".env"))

load_dotenv(env_path, override=True)


def resolve_llm_provider() -> str:
    load_dotenv(env_path, override=True)
    explicit = os.getenv("LLM_PROVIDER", "").strip().lower()
    if explicit in ("openai", "gemini"):
        return explicit

    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()

    if openai_key:
        return "openai"
    if gemini_key:
        return "gemini"

    raise ValueError(
        "No LLM API key found. Set OPENAI_API_KEY or GEMINI_API_KEY in your .env file."
    )


def get_llm():
    provider = resolve_llm_provider()
    temperature = 0.7
    max_tokens = 2048

    if provider == "gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise ValueError("GEMINI_API_KEY is required when LLM_PROVIDER=gemini")

        return ChatGoogleGenerativeAI(
            model=os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite"),
            temperature=temperature,
            max_output_tokens=max_tokens,
            google_api_key=api_key,
        )

    from langchain_openai import ChatOpenAI

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai")

    return ChatOpenAI(
        model=os.getenv("OPENAI_MODEL", "gpt-4o"),
        temperature=temperature,
        max_tokens=max_tokens,
        openai_api_key=api_key,
    )


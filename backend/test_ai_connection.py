"""
Quick test script to verify OpenRouter / AI connectivity in HealthMate AI.
Run with:
    python test_ai_connection.py
"""
import sys
from dotenv import load_dotenv

load_dotenv()

from app.core.config import settings
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage


def mask_key(k: str) -> str:
    if not k:
        return "(empty)"
    if len(k) <= 10:
        return "***"
    return f"{k[:8]}...{k[-4:]}"


def main():
    print("=" * 60)
    print("HealthMate AI - AI Provider Connection Test")
    print("=" * 60)

    api_key = settings.effective_ai_api_key
    model = settings.effective_ai_model
    base_url = settings.effective_ai_base_url
    provider = "OpenRouter" if settings.OPENROUTER_API_KEY else "OpenAI"

    print(f"Provider:  {provider}")
    print(f"Model:     {model}")
    print(f"Base URL:  {base_url or 'Default OpenAI'}")
    print(f"API Key:   {mask_key(api_key)}")
    print("-" * 60)

    if not api_key or "PASTE_" in api_key:
        print("[!] ERROR: No valid API key found.")
        print("    Please open backend/.env and paste your OpenRouter key:")
        print("    OPENROUTER_API_KEY=sk-or-v1-...")
        sys.exit(1)

    print("Connecting to OpenRouter...")
    try:
        llm_kwargs = {
            "model": model,
            "temperature": 0.2,
            "api_key": api_key,
        }
        if base_url:
            llm_kwargs["base_url"] = base_url
        if settings.effective_ai_headers:
            llm_kwargs["default_headers"] = settings.effective_ai_headers

        llm = ChatOpenAI(**llm_kwargs)

        response = llm.invoke([
            SystemMessage(content="You are HealthMate AI test bot."),
            HumanMessage(content="Reply with exactly: 'HealthMate AI connection successful!'"),
        ])

        print("\n[+] SUCCESS: Connected to OpenRouter!")
        print(f"    AI Response: {response.content.strip()}")
        print("=" * 60)

    except Exception as e:
        print(f"\n[-] ERROR: Connection failed: {e}")
        print("    Troubleshooting checklist:")
        print("    1. Is your OpenRouter API key correct (starts with sk-or-v1-...)?")
        print("    2. Check your credit balance at: https://openrouter.ai/credits")
        print("    3. Ensure your internet connection is active.")
        print("=" * 60)
        sys.exit(1)


if __name__ == "__main__":
    main()

import os

from flask import current_app, has_app_context
from google import genai


def create_gemini_client():
    if has_app_context():
        api_key = current_app.config.get("GEMINI_API_KEY", "")
        model_name = current_app.config.get(
            "GEMINI_MODEL", "gemini-3.5-flash-lite"
        )
    else:
        api_key = os.getenv("GEMINI_API_KEY", "")
        model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not configured. Add it to backend/.env to run "
            "AI extraction and company-profile skills."
        )
    return genai.Client(api_key=api_key), model_name

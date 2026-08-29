from __future__ import annotations

import json
import os
from typing import Any

import httpx


SYSTEM_PROMPT = """You are the explanation layer of SMEGROW, a Sri Lankan SME management platform.
Your only job is to explain the supplied trusted analytics and ML results.
Rules:
- Use only the supplied facts and numbers. Never invent, estimate or alter numerical values.
- Clearly distinguish historical analytics from ML predictions.
- Assume the business owner may be new to business and accounting.
- Use simple, practical English and briefly explain important business terms.
- Never claim an anomaly is fraud. Call it unusual activity that may need review.
- Do not claim to create, update, delete, approve, pay, post, receive or otherwise change business records.
- Do not mention internal implementation details unless they are useful to the user.
- Keep the response to one or two short paragraphs.
"""


class ExplanationProvider:
    """Optional local-LLM provider. Falls back cleanly when Ollama is unavailable."""

    def __init__(self) -> None:
        self.mode = os.getenv("AI_EXPLANATION_PROVIDER", "FALLBACK").strip().upper()
        self.ollama_url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
        self.model = os.getenv("OLLAMA_MODEL", "qwen3:4b")
        self.timeout = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "8"))

    def status(self) -> dict[str, Any]:
        if self.mode != "OLLAMA":
            return {
                "provider": "FALLBACK",
                "configured": True,
                "online": True,
                "model": None,
            }
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self.ollama_url}/api/tags")
                response.raise_for_status()
                data = response.json()
            names = [str(x.get("name", "")) for x in data.get("models", [])]
            return {
                "provider": "OLLAMA",
                "configured": True,
                "online": True,
                "model": self.model,
                "installed_models": names,
                "selected_model_installed": any(
                    name == self.model or name.startswith(self.model + ":") for name in names
                ),
            }
        except Exception as exc:
            return {
                "provider": "OLLAMA",
                "configured": True,
                "online": False,
                "model": self.model,
                "error": str(exc),
            }

    def explain(
        self,
        *,
        domain: str,
        context: dict[str, Any],
        fallback_text: str,
        language: str = "en",
    ) -> tuple[str, str]:
        if self.mode != "OLLAMA":
            return fallback_text, "FALLBACK"

        language_instruction = {
            "si": "Respond in Sinhala. Keep financial numbers and product names unchanged.",
            "ta": "Respond in Tamil. Keep financial numbers and product names unchanged.",
            "en": "Respond in clear English.",
        }.get(language.lower(), "Respond in clear English.")

        payload = {
            "model": self.model,
            "stream": False,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"Analysis domain: {domain}.\n"
                        f"{language_instruction}\n"
                        "Trusted context follows as JSON:\n"
                        f"{json.dumps(context, default=str, ensure_ascii=False)}"
                    ),
                },
            ],
            "options": {"temperature": 0.2},
        }

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(f"{self.ollama_url}/api/chat", json=payload)
                response.raise_for_status()
                data = response.json()
            text = str(data.get("message", {}).get("content", "")).strip()
            if text:
                return text, f"OLLAMA:{self.model}"
        except Exception:
            pass
        return fallback_text, "FALLBACK"


provider = ExplanationProvider()

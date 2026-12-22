"""
Internal multi-provider LLM client for CareerVision.

Reads configuration exclusively from backend environment variables / `.env`:
1. Google Gemini (`GEMINI_API_KEY`, `GEMINI_MODEL`)
2. Groq (`GROQ_API_KEY`, `GROQ_MODEL`)
3. OpenAI (`OPENAI_API_KEY`, `CAREERVISION_LLM_MODEL`)
4. Local Ollama (`OLLAMA_MODEL`, `OLLAMA_BASE_URL`)

Returns `(parsed_json, provider_label)` or `(None, "")` when unconfigured/unavailable
so callers fall back seamlessly to deterministic local scoring & question banks.
"""

from __future__ import annotations

import json
import os
import urllib.request
from typing import Any, Dict, Optional, Tuple

_LLM_ENV_VARS = ("GEMINI_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "OLLAMA_MODEL")


def has_configured_llm() -> bool:
    """Return True if at least one internal LLM provider is configured in environment variables."""
    return any(os.getenv(var, "").strip() for var in _LLM_ENV_VARS)


def call_openai_compat_json(
    url: str,
    api_key: str,
    model: str,
    prompt: str,
    timeout: int = 12,
    temperature: float = 0.3,
) -> Optional[Dict[str, Any]]:
    body = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": temperature,
            "response_format": {"type": "json_object"},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "CareerVision/1.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    content = raw["choices"][0]["message"]["content"].strip()
    if content.startswith("```"):
        content = content.strip("`").lstrip("json").strip()
    return json.loads(content)


def call_gemini_json(
    api_key: str,
    prompt: str,
    timeout: int = 12,
    temperature: float = 0.3,
) -> Optional[Dict[str, Any]]:
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    body = json.dumps(
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    text = raw["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(text)


def call_ollama_json(prompt: str, timeout: int = 12, temperature: float = 0.3) -> Optional[Dict[str, Any]]:
    model = os.getenv("OLLAMA_MODEL", "").strip()
    if not model:
        return None
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    body = json.dumps(
        {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
            "format": "json",
            "options": {"temperature": temperature},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    content = raw.get("message", {}).get("content", "")
    return json.loads(content) if content else None


def call_configured_llm_json(
    prompt: str,
    timeout: int = 12,
    temperature: float = 0.3,
) -> Tuple[Optional[Dict[str, Any]], str]:
    """Try configured internal LLM providers in priority order: Gemini -> Groq -> OpenAI -> Ollama."""
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key:
        try:
            parsed = call_gemini_json(gemini_key, prompt, timeout=timeout, temperature=temperature)
            if parsed:
                return parsed, "LLM Evaluator (Google Gemini)"
        except Exception:
            pass

    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        groq_candidates = []
        env_model = os.getenv("GROQ_MODEL", "").strip()
        if env_model:
            groq_candidates.append(env_model)
        for m in ("openai/gpt-oss-20b", "openai/gpt-oss-120b"):
            if m not in groq_candidates:
                groq_candidates.append(m)
        for groq_model in groq_candidates:
            try:
                parsed = call_openai_compat_json(
                    "https://api.groq.com/openai/v1/chat/completions",
                    groq_key,
                    groq_model,
                    prompt,
                    timeout=timeout,
                    temperature=temperature,
                )
                if parsed:
                    return parsed, f"LLM Evaluator (Groq {groq_model})"
            except Exception:
                continue

    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if openai_key:
        try:
            oai_model = os.getenv("CAREERVISION_LLM_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
            parsed = call_openai_compat_json(
                "https://api.openai.com/v1/chat/completions",
                openai_key,
                oai_model,
                prompt,
                timeout=timeout,
                temperature=temperature,
            )
            if parsed:
                return parsed, "LLM Evaluator (OpenAI API)"
        except Exception:
            pass

    if os.getenv("OLLAMA_MODEL", "").strip():
        try:
            parsed = call_ollama_json(prompt, timeout=timeout, temperature=temperature)
            if parsed:
                return parsed, f"Local LLM ({os.getenv('OLLAMA_MODEL').strip()})"
        except Exception:
            pass

    return None, ""

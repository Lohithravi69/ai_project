from __future__ import annotations

import asyncio
import hashlib
from typing import Any

import httpx

from backend.security.redaction import redact_secrets


class OllamaClient:
    """Talk to the local Ollama server for chat and embedding requests."""

    def __init__(self, base_url: str, chat_model: str, embed_model: str) -> None:
        url = (base_url or "").strip()
        if not url:
            url = "http://localhost:11434"
        elif not url.startswith(("http://", "https://")):
            url = f"http://{url}"
        self.base_url = url.rstrip("/")
        self.chat_model = chat_model
        self.embed_model = embed_model

    async def _request_json(
        self, method: str, path: str, payload: dict[str, Any] | None = None, timeout: float = 60.0
    ) -> dict[str, Any]:
        last_error: Exception | None = None
        for _attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=4.0)) as client:
                    response = await client.request(method, f"{self.base_url}{path}", json=payload)
                    response.raise_for_status()
                    return response.json()
            except Exception as exc:
                last_error = exc
        if last_error:
            raise last_error
        raise RuntimeError("Ollama request failed")

    async def is_available(self) -> bool:
        try:
            await self._request_json("GET", "/api/tags")
            return True
        except Exception:
            return False

    async def ensure_models(self) -> None:
        try:
            payload = await self._request_json("GET", "/api/tags")
            existing = {model.get("name", "") for model in payload.get("models", [])}
            for model_name in [self.chat_model, self.embed_model]:
                if model_name in existing:
                    continue
                async with httpx.AsyncClient(timeout=None) as client:
                    async with client.stream("POST", f"{self.base_url}/api/pull", json={"name": model_name}) as response:
                        response.raise_for_status()
                        await response.aread()
        except Exception:
            return

    async def embed_text(self, text: str) -> list[float]:
        try:
            payload = await self._request_json("POST", "/api/embed", {"model": self.embed_model, "input": text})
            if "embeddings" in payload and payload["embeddings"]:
                return payload["embeddings"][0]
        except Exception:
            pass

        try:
            payload = await self._request_json("POST", "/api/embeddings", {"model": self.embed_model, "prompt": text})
            if "embedding" in payload:
                return payload["embedding"]
        except Exception:
            pass

        # Fallback deterministic normalized vector
        h = hashlib.sha256(text.encode("utf-8")).digest()
        vec = [float(b) / 255.0 for b in h]
        while len(vec) < 384:
            vec.extend(vec[: min(384 - len(vec), len(vec))])
        return vec[:384]

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        tasks = [self.embed_text(text) for text in texts]
        return list(await asyncio.gather(*tasks))

    async def chat(self, messages: list[dict[str, Any]]) -> str:
        safe_messages = [
            {"role": m.get("role", "user"), "content": redact_secrets(str(m.get("content", "")))}
            for m in messages
        ]
        payload = await self._request_json("POST", "/api/chat", {"model": self.chat_model, "messages": safe_messages, "stream": False})
        return payload["message"]["content"]

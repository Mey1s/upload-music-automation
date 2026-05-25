from __future__ import annotations

import json
import logging
import re

import httpx

from src.config import Settings
from src.genre import GENRE_GUIDANCE
from src.models import SongPrompt

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are a professional songwriter for Funk, Soul, Disco, and R&B music.
You output ONLY valid JSON with no markdown fences or extra text.

Required JSON schema:
{
  "genre": "<must match assigned genre exactly>",
  "title": "<song title, max 80 chars>",
  "style_tags": "<comma-separated production/instrument tags, max 200 chars>",
  "lyrics": "<full lyrics with [Verse], [Chorus], [Bridge] sections>",
  "mood": "<short mood description>",
  "tempo_hint": "<e.g. 95 BPM, mid-tempo>"
}

Rules:
- Write ONLY for the assigned genre provided in the user message.
- Do NOT invent a vocalist name or artist name.
- No profanity or slurs.
- Lyrics should be singable, 2-3 minutes when performed.
- Keep lyrics under 3500 characters.
- title must be creative and unique.
"""


class OllamaClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model

    def generate_prompt(self, genre: str, *, dry_run: bool = False) -> SongPrompt:
        if dry_run:
            from src.genre import SEED_LYRICS

            title, tags, lyrics = SEED_LYRICS.get(
                genre, SEED_LYRICS["Soul"]
            )
            return SongPrompt(
                genre=genre,
                title=f"{title} (dry)",
                style_tags=tags.split(", ")[1] if ", " in tags else tags,
                lyrics=lyrics,
                mood="uplifting",
                tempo_hint="100 BPM",
            )

        guidance = GENRE_GUIDANCE.get(genre, "")
        user_msg = (
            f"Assigned genre: {genre}\n"
            f"Genre guidance: {guidance}\n\n"
            "Write a completely original song concept for this genre only. "
            "Return JSON matching the schema."
        )

        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            "stream": False,
            "format": "json",
        }

        last_error: Exception | None = None
        for attempt in range(3):
            try:
                with httpx.Client(timeout=120.0) as client:
                    resp = client.post(
                        f"{self.base_url}/api/chat",
                        json=payload,
                    )
                    resp.raise_for_status()
                    content = resp.json()["message"]["content"]
                data = _parse_json(content)
                data["genre"] = genre
                return SongPrompt.model_validate(data)
            except Exception as e:
                last_error = e
                logger.warning("Ollama attempt %s failed: %s", attempt + 1, e)

        raise RuntimeError(f"Ollama failed after 3 attempts: {last_error}") from last_error


def _parse_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)

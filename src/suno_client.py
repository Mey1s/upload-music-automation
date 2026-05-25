from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import httpx

from src.config import Settings
from src.models import PersonaState, SongPrompt

logger = logging.getLogger(__name__)


class SunoError(Exception):
    pass


class SunoClient:
    def __init__(self, settings: Settings, *, dry_run: bool = False):
        self.settings = settings
        self.dry_run = dry_run
        self.base_url = settings.suno_base_url.rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {settings.suno_api_key}",
            "Content-Type": "application/json",
        }

    def _request(
        self,
        method: str,
        path: str,
        *,
        json: dict | None = None,
        params: dict | None = None,
    ) -> dict[str, Any]:
        if self.dry_run:
            return self._mock_response(method, path, json=json, params=params)

        url = f"{self.base_url}{path}"
        for attempt in range(5):
            with httpx.Client(timeout=120.0) as client:
                resp = client.request(
                    method, url, headers=self._headers, json=json, params=params
                )
            if resp.status_code in (429, 430) and attempt < 4:
                wait = 2 ** attempt
                logger.warning("Rate limited, retrying in %ss", wait)
                time.sleep(wait)
                continue
            data = resp.json()
            if data.get("code") != 200:
                raise SunoError(f"Suno API error {data.get('code')}: {data.get('msg')}")
            return data
        raise SunoError("Suno API rate limit exceeded")

    def _mock_response(
        self,
        method: str,
        path: str,
        *,
        json: dict | None = None,
        params: dict | None = None,
    ) -> dict[str, Any]:
        if path == "/api/v1/generate/credit":
            return {"code": 200, "msg": "success", "data": 999}
        if path == "/api/v1/generate":
            return {"code": 200, "msg": "success", "data": {"taskId": "dry-task-001"}}
        if path == "/api/v1/wav/record-info":
            return {
                "code": 200,
                "msg": "success",
                "data": {
                    "successFlag": "SUCCESS",
                    "response": {"audioWavUrl": "https://example.com/dry.wav"},
                },
            }
        if path == "/api/v1/generate/record-info":
            return {
                "code": 200,
                "msg": "success",
                "data": {
                    "status": "SUCCESS",
                    "response": {
                        "data": [
                            {
                                "id": "dry-audio-001",
                                "title": json.get("title", "Dry Run") if json else "Dry",
                                "audio_url": "https://example.com/dry.mp3",
                                "duration": 180,
                            },
                            {
                                "id": "dry-audio-002",
                                "title": "Dry Run Alt",
                                "audio_url": "https://example.com/dry2.mp3",
                                "duration": 175,
                            },
                        ]
                    },
                },
            }
        if path == "/api/v1/generate/generate-persona":
            return {
                "code": 200,
                "msg": "success",
                "data": {"personaId": "dry-persona-001"},
            }
        if path == "/api/v1/wav/generate":
            return {"code": 200, "msg": "success", "data": {"taskId": "dry-wav-001"}}
        return {"code": 200, "msg": "success", "data": {}}

    def get_credits(self) -> int:
        data = self._request("GET", "/api/v1/generate/credit")
        return int(data["data"])

    def generate_music(
        self,
        *,
        title: str,
        style: str,
        lyrics: str,
        persona_id: str | None = None,
    ) -> str:
        payload: dict[str, Any] = {
            "customMode": True,
            "instrumental": False,
            "prompt": lyrics,
            "style": style,
            "title": title,
            "model": self.settings.suno_model,
            "callBackUrl": self.settings.callback_url,
        }
        if persona_id:
            payload["personaId"] = persona_id
            payload["personaModel"] = "style_persona"

        data = self._request("POST", "/api/v1/generate", json=payload)
        return data["data"]["taskId"]

    def get_generation_status(self, task_id: str) -> dict[str, Any]:
        data = self._request(
            "GET",
            "/api/v1/generate/record-info",
            params={"taskId": task_id},
        )
        return data["data"]

    def poll_generation(self, task_id: str) -> list[dict[str, Any]]:
        for attempt in range(self.settings.poll_max_attempts):
            info = self.get_generation_status(task_id)
            status = info.get("status", "")
            if status == "SUCCESS":
                tracks = info.get("response", {}).get("data", [])
                if tracks:
                    return tracks
                raise SunoError("SUCCESS but no tracks in response")
            if status in ("FAILED", "ERROR"):
                raise SunoError(f"Generation failed: {status}")
            logger.info(
                "Task %s status=%s (attempt %s/%s)",
                task_id,
                status,
                attempt + 1,
                self.settings.poll_max_attempts,
            )
            time.sleep(self.settings.poll_interval_seconds)
        raise SunoError(f"Generation timed out for task {task_id}")

    def create_persona(
        self,
        task_id: str,
        audio_id: str,
        name: str,
        description: str,
        style: str,
    ) -> str:
        payload = {
            "taskId": task_id,
            "audioId": audio_id,
            "name": name,
            "description": description,
            "style": style,
            "vocalStart": 0,
            "vocalEnd": 25,
        }
        data = self._request("POST", "/api/v1/generate/generate-persona", json=payload)
        return data["data"]["personaId"]

    def convert_to_wav(self, music_task_id: str, audio_id: str) -> str:
        payload = {
            "taskId": music_task_id,
            "audioId": audio_id,
            "callBackUrl": self.settings.callback_url,
        }
        data = self._request("POST", "/api/v1/wav/generate", json=payload)
        return data["data"]["taskId"]

    def poll_wav(self, wav_task_id: str) -> str:
        for attempt in range(self.settings.poll_max_attempts):
            data = self._request(
                "GET",
                "/api/v1/wav/record-info",
                params={"taskId": wav_task_id},
            )
            info = data["data"]
            flag = info.get("successFlag", "")
            if flag == "SUCCESS":
                url = info.get("response", {}).get("audioWavUrl")
                if url:
                    return url
                raise SunoError("WAV SUCCESS but no URL")
            if flag in ("CREATE_TASK_FAILED", "GENERATE_WAV_FAILED", "CALLBACK_EXCEPTION"):
                raise SunoError(f"WAV conversion failed: {flag}")
            logger.info("WAV task %s flag=%s", wav_task_id, flag)
            time.sleep(self.settings.poll_interval_seconds)
        raise SunoError(f"WAV conversion timed out for {wav_task_id}")

    def download_file(self, url: str, dest: Path) -> Path:
        if self.dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(b"RIFF" + b"\x00" * 100)
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        with httpx.Client(timeout=300.0, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()
            dest.write_bytes(resp.content)
        return dest

    def pick_variant(self, tracks: list[dict[str, Any]]) -> dict[str, Any]:
        if not tracks:
            raise SunoError("No tracks to pick from")
        if self.settings.prefer_first_variant or len(tracks) == 1:
            return tracks[0]
        return min(tracks, key=lambda t: len(t.get("title", "")))

    def generate_seed_track(
        self, genre: str, title: str, style: str, lyrics: str
    ) -> tuple[str, dict[str, Any]]:
        task_id = self.generate_music(
            title=title, style=style, lyrics=lyrics, persona_id=None
        )
        time.sleep(1)
        tracks = self.poll_generation(task_id)
        track = self.pick_variant(tracks)
        return task_id, track

    def generate_with_prompt(
        self, prompt: SongPrompt, persona_id: str
    ) -> tuple[str, dict[str, Any]]:
        style = prompt.suno_style(self.settings.vocalist_style)
        task_id = self.generate_music(
            title=prompt.title,
            style=style,
            lyrics=prompt.lyrics,
            persona_id=persona_id,
        )
        time.sleep(1)
        tracks = self.poll_generation(task_id)
        track = self.pick_variant(tracks)
        return task_id, track

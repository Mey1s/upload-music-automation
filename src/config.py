from __future__ import annotations

import random
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.models import ALLOWED_GENRES, Genre


def _load_yaml_config() -> dict:
    path = Path("config.yaml")
    if not path.exists():
        return {}
    with path.open() as f:
        return yaml.safe_load(f) or {}


_yaml = _load_yaml_config()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    suno_api_key: str = ""
    artist_name: str = "Unknown Artist"
    songwriter_name: str = ""
    composer_name: str = ""

    genres: list[str] = Field(default_factory=lambda: list(ALLOWED_GENRES))
    genre_rotation: Literal["round_robin", "random"] = "round_robin"
    album_genre: str = "Funk"
    seed_persona_genre: str = "Soul"
    track_count: int = 8

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "gemma4:e4b"

    suno_base_url: str = "https://api.sunoapi.org"
    suno_model: str = "V5"

    callback_host: str = "127.0.0.1"
    callback_port: int = 8765

    poll_interval_seconds: int = 30
    poll_max_attempts: int = 20
    prefer_first_variant: bool = True

    persona_path: Path = Path("state/persona.json")
    output_dir: Path = Path("output/albums")
    distrokid_browser_dir: Path = Path(".distrokid-browser")
    distrokid_headless: bool = False
    auto_submit: bool = False

    vocalist_style: str = (
        "consistent soulful male vocalist, warm tone, expressive phrasing"
    )

    def __init__(self, **kwargs):
        merged = {**_yaml, **kwargs}
        if "songwriter_name" not in merged or not merged.get("songwriter_name"):
            merged.setdefault("songwriter_name", merged.get("artist_name", ""))
        if "composer_name" not in merged or not merged.get("composer_name"):
            merged.setdefault("composer_name", merged.get("artist_name", ""))
        super().__init__(**merged)

    @property
    def callback_url(self) -> str:
        return f"http://{self.callback_host}:{self.callback_port}/callback"

    def assign_genres(
        self,
        count: int,
        *,
        rotation: str | None = None,
        seed: int | None = None,
        override: str | None = None,
    ) -> list[str]:
        if override:
            return [override] * count

        mode = rotation or self.genre_rotation
        genres = self.genres or list(ALLOWED_GENRES)

        if mode == "random":
            rng = random.Random(seed)
            return [rng.choice(genres) for _ in range(count)]

        return [genres[i % len(genres)] for i in range(count)]

    def validate_genre(self, genre: str) -> str:
        Genre.from_str(genre)
        return genre


def get_settings() -> Settings:
    return Settings()

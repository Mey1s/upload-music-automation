from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

from src.album import (
    album_dir,
    ensure_cover,
    init_manifest,
    is_track_complete,
    load_manifest,
    save_manifest,
    track_filename,
    update_track_manifest,
    write_metadata,
)
from src.callback_server import CallbackServer
from src.config import Settings
from src.genre import SEED_LYRICS
from src.models import PersonaState, SongPrompt, TrackManifestEntry
from src.ollama_client import OllamaClient
from src.suno_client import SunoClient, SunoError

logger = logging.getLogger(__name__)


def load_persona(settings: Settings) -> PersonaState | None:
    path = settings.persona_path
    if not path.exists():
        return None
    return PersonaState.model_validate_json(path.read_text())


def save_persona(settings: Settings, persona: PersonaState) -> None:
    settings.persona_path.parent.mkdir(parents=True, exist_ok=True)
    settings.persona_path.write_text(persona.model_dump_json(indent=2))


def init_persona(
    settings: Settings,
    *,
    seed_genre: str | None = None,
    dry_run: bool = False,
) -> PersonaState:
    genre = seed_genre or settings.seed_persona_genre
    settings.validate_genre(genre)

    title, style_base, lyrics = SEED_LYRICS.get(genre, SEED_LYRICS["Soul"])
    style = f"{genre}, {style_base}, {settings.vocalist_style}"

    callback = CallbackServer(settings.callback_host, settings.callback_port)
    callback.start()
    try:
        suno = SunoClient(settings, dry_run=dry_run)
        if not dry_run and not settings.suno_api_key:
            raise ValueError("SUNO_API_KEY is required")

        logger.info("Generating seed track for persona (%s)...", genre)
        task_id, track = suno.generate_seed_track(genre, title, style, lyrics)
        audio_id = track["id"]

        logger.info("Creating persona from audio %s...", audio_id)
        persona_id = suno.create_persona(
            task_id=task_id,
            audio_id=audio_id,
            name=f"{settings.artist_name} Vocalist",
            description=(
                f"Consistent {settings.vocalist_style} across "
                f"Funk, Soul, Disco, and R&B"
            ),
            style=genre,
        )

        persona = PersonaState(
            persona_id=persona_id,
            seed_task_id=task_id,
            seed_audio_id=audio_id,
            seed_genre=genre,
            created_at=datetime.now(),
        )
        save_persona(settings, persona)
        logger.info("Persona saved: %s", persona_id)
        return persona
    finally:
        callback.stop()


def generate_album(
    settings: Settings,
    album_name: str,
    *,
    track_count: int | None = None,
    rotation: str | None = None,
    seed: int | None = None,
    genre_override: str | None = None,
    cover_path: Path | None = None,
    dry_run: bool = False,
    prompts_only: bool = False,
) -> Path:
    count = track_count or settings.track_count
    persona = load_persona(settings)
    if not persona and not dry_run and not prompts_only:
        raise ValueError(
            "No persona found. Run 'music-automation init-persona' first."
        )

    path = album_dir(settings, album_name)
    manifest = load_manifest(path)
    if manifest is None:
        path, manifest = init_manifest(settings, album_name)

    genres = settings.assign_genres(
        count, rotation=rotation, seed=seed, override=genre_override
    )
    ollama = OllamaClient(settings)

    if prompts_only:
        for i, genre in enumerate(genres, start=1):
            prompt = ollama.generate_prompt(genre, dry_run=dry_run)
            print(json.dumps({"track": i, **prompt.model_dump()}, indent=2))
        return path

    callback = CallbackServer(settings.callback_host, settings.callback_port)
    callback.start()
    try:
        suno = SunoClient(settings, dry_run=dry_run)
        if not dry_run and not settings.suno_api_key:
            raise ValueError("SUNO_API_KEY is required")

        if not dry_run:
            credits = suno.get_credits()
            logger.info("Suno credits remaining: %s", credits)
            if credits < count * 2:
                logger.warning(
                    "Low credits (%s); each track uses ~2 generations", credits
                )

        persona_id = persona.persona_id if persona else "dry-persona-001"

        for i, genre in enumerate(genres, start=1):
            existing = next(
                (t for t in manifest.tracks if t.track_number == i), None
            )
            if existing and is_track_complete(existing):
                logger.info("Track %s already downloaded, skipping", i)
                continue

            logger.info("Track %s/%s — genre: %s", i, count, genre)
            try:
                prompt = ollama.generate_prompt(genre, dry_run=dry_run)
                task_id, track = suno.generate_with_prompt(prompt, persona_id)
                audio_id = track["id"]

                wav_task_id = suno.convert_to_wav(task_id, audio_id)
                wav_url = suno.poll_wav(wav_task_id)

                filename = track_filename(i, prompt.title)
                dest = path / filename
                suno.download_file(wav_url, dest)

                entry = TrackManifestEntry(
                    track_number=i,
                    genre=genre,
                    title=prompt.title,
                    filename=filename,
                    suno_task_id=task_id,
                    suno_audio_id=audio_id,
                    wav_task_id=wav_task_id,
                    status="downloaded",
                )
                update_track_manifest(manifest, entry)
                save_manifest(path, manifest)
                logger.info("Saved %s", dest)
            except (SunoError, Exception) as e:
                logger.error("Track %s failed: %s", i, e)
                entry = TrackManifestEntry(
                    track_number=i,
                    genre=genre,
                    title=existing.title if existing else f"Track {i}",
                    filename=existing.filename if existing else "",
                    suno_task_id=existing.suno_task_id if existing else "",
                    suno_audio_id=existing.suno_audio_id if existing else "",
                    status="failed",
                    error=str(e),
                )
                update_track_manifest(manifest, entry)
                save_manifest(path, manifest)

        ensure_cover(path, album_name, cover_path)
        write_metadata(settings, path, manifest)
        return path
    finally:
        callback.stop()


def generate_prompts(
    settings: Settings,
    count: int,
    *,
    rotation: str | None = None,
    seed: int | None = None,
    genre_override: str | None = None,
    dry_run: bool = False,
) -> list[SongPrompt]:
    genres = settings.assign_genres(
        count, rotation=rotation, seed=seed, override=genre_override
    )
    ollama = OllamaClient(settings)
    return [ollama.generate_prompt(g, dry_run=dry_run) for g in genres]

from __future__ import annotations

import json
import logging
import sys

import click

from src.config import get_settings
from src.distrokid_upload import upload_album
from src.pipeline import (
    generate_album,
    generate_prompts,
    init_persona,
    load_persona,
)
from src.suno_client import SunoClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


@click.group()
@click.option("--config", "config_path", default="config.yaml", help="Config YAML path")
@click.pass_context
def main(ctx: click.Context, config_path: str) -> None:
    """Funk / Soul / Disco / R&B album automation."""
    ctx.ensure_object(dict)
    ctx.obj["settings"] = get_settings()


@main.command("prompts")
@click.option("--count", default=4, help="Number of prompts to generate")
@click.option("--rotation", type=click.Choice(["round_robin", "random"]), default=None)
@click.option("--seed", type=int, default=None, help="Random seed for genre assignment")
@click.option("--genre", default=None, help="Override genre for all prompts")
@click.option("--dry-run", is_flag=True, help="Use template prompts without Ollama")
@click.pass_context
def prompts_cmd(
    ctx: click.Context,
    count: int,
    rotation: str | None,
    seed: int | None,
    genre: str | None,
    dry_run: bool,
) -> None:
    """Generate song prompts via Ollama (dry-run skips API)."""
    settings = ctx.obj["settings"]
    results = generate_prompts(
        settings,
        count,
        rotation=rotation,
        seed=seed,
        genre_override=genre,
        dry_run=dry_run,
    )
    for i, p in enumerate(results, 1):
        click.echo(json.dumps({"track": i, **p.model_dump()}, indent=2))


@main.command("credits")
@click.option("--dry-run", is_flag=True)
@click.pass_context
def credits_cmd(ctx: click.Context, dry_run: bool) -> None:
    """Check remaining Suno API credits."""
    settings = ctx.obj["settings"]
    suno = SunoClient(settings, dry_run=dry_run)
    c = suno.get_credits()
    click.echo(f"Remaining credits: {c}")


@main.command("init-persona")
@click.option("--seed-genre", default=None, help="Genre for seed track (default: Soul)")
@click.option("--dry-run", is_flag=True, help="Mock Suno API calls")
@click.pass_context
def init_persona_cmd(
    ctx: click.Context, seed_genre: str | None, dry_run: bool
) -> None:
    """Create vocalist persona from a seed track."""
    settings = ctx.obj["settings"]
    persona = init_persona(settings, seed_genre=seed_genre, dry_run=dry_run)
    click.echo(f"Persona created: {persona.persona_id}")
    click.echo(f"Saved to: {settings.persona_path}")


@main.command("generate-album")
@click.option("--album-name", required=True)
@click.option("--tracks", default=None, type=int)
@click.option("--rotation", type=click.Choice(["round_robin", "random"]), default=None)
@click.option("--seed", type=int, default=None)
@click.option("--genre", default=None)
@click.option("--cover", type=click.Path(exists=True, path_type=str), default=None)
@click.option("--dry-run", is_flag=True)
@click.option("--prompts-only", is_flag=True)
@click.pass_context
def generate_album_cmd(
    ctx: click.Context,
    album_name: str,
    tracks: int | None,
    rotation: str | None,
    seed: int | None,
    genre: str | None,
    cover: str | None,
    dry_run: bool,
    prompts_only: bool,
) -> None:
    """Generate album tracks via Ollama + Suno."""
    from pathlib import Path

    settings = ctx.obj["settings"]
    path = generate_album(
        settings,
        album_name,
        track_count=tracks,
        rotation=rotation,
        seed=seed,
        genre_override=genre,
        cover_path=Path(cover) if cover else None,
        dry_run=dry_run,
        prompts_only=prompts_only,
    )
    click.echo(f"Album directory: {path}")


@main.command("upload")
@click.option("--album-dir", required=True, type=click.Path(exists=True, path_type=str))
@click.option("--dry-run", is_flag=True)
@click.pass_context
def upload_cmd(ctx: click.Context, album_dir: str, dry_run: bool) -> None:
    """Upload album to DistroKid via Playwright."""
    from pathlib import Path

    settings = ctx.obj["settings"]
    upload_album(settings, Path(album_dir), dry_run=dry_run)


@main.command("run")
@click.option("--album-name", required=True)
@click.option("--tracks", default=None, type=int)
@click.option("--rotation", type=click.Choice(["round_robin", "random"]), default=None)
@click.option("--seed", type=int, default=None)
@click.option("--genre", default=None)
@click.option("--cover", type=click.Path(exists=True, path_type=str), default=None)
@click.option("--no-upload", is_flag=True, help="Skip DistroKid upload")
@click.option("--dry-run", is_flag=True)
@click.pass_context
def run_cmd(
    ctx: click.Context,
    album_name: str,
    tracks: int | None,
    rotation: str | None,
    seed: int | None,
    genre: str | None,
    cover: str | None,
    no_upload: bool,
    dry_run: bool,
) -> None:
    """Full pipeline: generate album, then upload to DistroKid."""
    from pathlib import Path

    settings = ctx.obj["settings"]

    if load_persona(settings) is None and not dry_run:
        click.echo("No persona found. Running init-persona first...")
        init_persona(settings, dry_run=dry_run)

    path = generate_album(
        settings,
        album_name,
        track_count=tracks,
        rotation=rotation,
        seed=seed,
        genre_override=genre,
        cover_path=Path(cover) if cover else None,
        dry_run=dry_run,
    )
    click.echo(f"Album generated: {path}")

    if not no_upload:
        upload_album(settings, path, dry_run=dry_run)


if __name__ == "__main__":
    main()

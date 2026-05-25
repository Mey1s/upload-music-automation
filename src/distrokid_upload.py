from __future__ import annotations

import json
import logging
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

from src.config import Settings
from src.distrokid_selectors import (
    ACTION_TIMEOUT,
    LOGIN_URL,
    NAV_TIMEOUT,
    SELECTORS,
    UPLOAD_URL,
)

logger = logging.getLogger(__name__)


def _debug_dump(page: Page, debug_dir: Path, name: str) -> None:
    debug_dir.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=debug_dir / f"{name}.png", full_page=True)
    (debug_dir / f"{name}.html").write_text(page.content())


def upload_album(
    settings: Settings,
    album_path: Path,
    *,
    dry_run: bool = False,
) -> None:
    meta_path = album_path / "metadata.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"metadata.json not found in {album_path}")

    metadata = json.loads(meta_path.read_text())
    cover = album_path / "cover.jpg"
    tracks = metadata.get("tracks", [])
    if not tracks:
        raise ValueError("No tracks in metadata.json")

    if dry_run:
        logger.info("[dry-run] Would upload album %s with %s tracks", album_path, len(tracks))
        return

    browser_dir = settings.distrokid_browser_dir.resolve()
    browser_dir.mkdir(parents=True, exist_ok=True)
    debug_dir = Path("output/debug")

    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(browser_dir),
            headless=settings.distrokid_headless,
            slow_mo=100,
        )
        page = context.new_page()
        page.set_default_timeout(NAV_TIMEOUT)

        try:
            page.goto(LOGIN_URL, wait_until="domcontentloaded")
            logger.info(
                "If not logged in, sign in to DistroKid in the browser window. "
                "Press Enter in the terminal when ready..."
            )
            input()

            page.goto(UPLOAD_URL, wait_until="domcontentloaded")
            _try_click_album(page)

            _fill_if_visible(page, SELECTORS["album_title"], metadata.get("album", ""))
            _fill_if_visible(page, SELECTORS["artist_name"], metadata.get("artist", ""))
            _select_genre(page, metadata.get("primary_genre", "Funk"))

            if cover.exists():
                _upload_file(page, SELECTORS["cover_upload"], cover)

            for i, track in enumerate(tracks):
                wav = album_path / track["filename"]
                if not wav.exists():
                    logger.warning("Missing file %s, skipping", wav)
                    continue
                if i > 0:
                    _try_click(page, SELECTORS["add_track"])
                _fill_if_visible(page, SELECTORS["track_title"], track.get("title", ""))
                _upload_file(page, SELECTORS["track_audio"], wav)
                _fill_if_visible(
                    page, SELECTORS["songwriter"], track.get("songwriter", metadata.get("songwriter", ""))
                )
                _fill_if_visible(
                    page, SELECTORS["composer"], track.get("composer", metadata.get("composer", ""))
                )
                logger.info("Uploaded track: %s", track.get("title"))

            if settings.auto_submit:
                _try_click(page, SELECTORS["submit"])
                logger.info("Submitted release.")
            else:
                logger.info(
                    "Stopped before final submit. Review the form and check legal boxes manually."
                )
                input("Press Enter when done reviewing...")

        except Exception as e:
            _debug_dump(page, debug_dir, "distrokid-error")
            logger.exception("DistroKid upload failed: %s", e)
            raise
        finally:
            context.close()


def _try_click(page: Page, selector: str) -> bool:
    try:
        loc = page.locator(selector).first
        if loc.is_visible(timeout=ACTION_TIMEOUT):
            loc.click()
            return True
    except Exception:
        pass
    return False


def _try_click_album(page: Page) -> None:
    for key in ("album_option", "album_option_alt"):
        if _try_click(page, SELECTORS[key]):
            return
    logger.warning("Could not find album option — select Album manually if needed")


def _fill_if_visible(page: Page, selector: str, value: str) -> bool:
    if not value:
        return False
    try:
        loc = page.locator(selector).first
        if loc.is_visible(timeout=5000):
            loc.fill(value)
            return True
    except Exception:
        pass
    return False


def _select_genre(page: Page, genre: str) -> bool:
    try:
        loc = page.locator(SELECTORS["genre_select"]).first
        if loc.is_visible(timeout=5000):
            loc.select_option(label=genre)
            return True
    except Exception:
        pass
    logger.warning("Could not auto-select genre %s — set manually", genre)
    return False


def _upload_file(page: Page, selector: str, path: Path) -> bool:
    try:
        loc = page.locator(selector).first
        if loc.count() > 0:
            loc.set_input_files(str(path.resolve()))
            return True
    except Exception:
        pass
    # Fallback: any file input on page
    try:
        inputs = page.locator('input[type="file"]')
        for i in range(inputs.count()):
            inp = inputs.nth(i)
            accept = inp.get_attribute("accept") or ""
            if path.suffix.lower() == ".wav" and "audio" not in accept and "wav" not in accept.lower():
                if "image" in accept:
                    continue
            inp.set_input_files(str(path.resolve()))
            return True
    except Exception as e:
        logger.warning("File upload fallback failed: %s", e)
    return False

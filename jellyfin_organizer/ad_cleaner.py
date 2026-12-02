"""Detection of promo/ad videos (e.g. BLUDV.mp4) bundled in torrent releases."""

from pathlib import Path
import re
from typing import Any

# Filenames (without extension) that are strictly torrent-site promo/ad clips.
_AD_FILENAME_RE = re.compile(
    r"^(?:"
    r"bludv|wolverdon(?:filmes)?|comando(?:torrents|filmes)?|"
    r"baixe[\s._-]*do[\s._-]*original|acesse[\s._-]*o[\s._-]*original|"
    r"www\.[a-z0-9.-]+\.[a-z]{2,}|"
    r"promo(?:cao)?|propaganda|leia[\s._-]*antes"
    r")$",
    re.IGNORECASE,
)

# Max duration in ticks for safety (5 minutes = 300s * 10_000_000 ticks/s).
_MAX_AD_TICKS = 300 * 10_000_000


def is_ad_video(item: dict[str, Any]) -> bool:
    """Return True if a Jellyfin Movie/Episode item is a torrent-site promo/ad clip."""
    if item.get("Type") not in {"Movie", "Episode"}:
        return False

    raw_path = item.get("Path") or ""
    stem = Path(raw_path).stem.strip() if raw_path else (item.get("Name") or "").strip()
    if not stem:
        return False

    if not _AD_FILENAME_RE.match(stem):
        return False

    run_time = item.get("RunTimeTicks")
    if run_time is not None and run_time > _MAX_AD_TICKS:
        return False

    return True

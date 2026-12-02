"""Route misclassified TV episodes from torrents/ to media/tv/ on the same HDD."""

from pathlib import Path
import re
import shutil

from .parser import ParsedMedia

_VIDEO_AND_SUB_EXTS = {".mkv", ".mp4", ".avi", ".mov", ".m4v", ".srt", ".ass", ".ssa", ".vtt"}
_INVALID_WIN_CHARS = re.compile(r'[<>:"/\\|?*]')


def sanitize_folder_name(name: str) -> str:
    """Make a series title safe for Windows/SMB directory names."""
    cleaned = _INVALID_WIN_CHARS.sub("", name).strip(" .")
    return cleaned or "Unknown Series"


def map_server_path_to_smb(
    server_path: str,
    server_prefix: str = "/WD_2TB_01_FilmesESeries",
    smb_root: str = r"\\pennerserver2\WD_2TB",
) -> Path | None:
    """Convert a Linux server path inside WD_2TB to its Windows SMB path."""
    norm_server = server_path.replace("\\", "/")
    norm_prefix = server_prefix.rstrip("/")
    if not norm_server.startswith(norm_prefix + "/"):
        return None
    rel = norm_server[len(norm_prefix) + 1 :]
    return Path(smb_root) / Path(*rel.split("/"))


def move_episode_to_tv_library(
    server_path: str,
    series_name: str,
    parsed: ParsedMedia,
    server_prefix: str = "/WD_2TB_01_FilmesESeries",
    smb_root: str = r"\\pennerserver2\WD_2TB",
    tv_subpath: str = "media/tv",
    dry_run: bool = False,
) -> Path | None:
    """Move an episode file on the same HDD from torrents/ into media/tv/<Series>/Season XX/."""
    if parsed.season is None:
        return None

    src_file = map_server_path_to_smb(server_path, server_prefix=server_prefix, smb_root=smb_root)
    if src_file is None or not src_file.exists():
        return None

    safe_series = sanitize_folder_name(series_name)
    season_dir = f"Season {parsed.season:02d}"
    dest_dir = Path(smb_root) / Path(*tv_subpath.split("/")) / safe_series / season_dir
    dest_file = dest_dir / src_file.name

    if dry_run:
        return dest_file

    dest_dir.mkdir(parents=True, exist_ok=True)

    # Move the video file and any matching sidecar subtitles in the same source folder.
    src_dir = src_file.parent
    stem = src_file.stem
    for candidate in list(src_dir.iterdir()):
        if not candidate.is_file():
            continue
        if candidate.suffix.lower() in _VIDEO_AND_SUB_EXTS and (
            candidate == src_file or candidate.stem.startswith(stem)
        ):
            shutil.move(str(candidate), str(dest_dir / candidate.name))
        elif candidate.name.lower() == "movie.nfo" or candidate.suffix.lower() == ".nfo":
            candidate.unlink(missing_ok=True)

    # Clean up empty torrent subfolder if all files were moved/removed.
    try:
        if not any(src_dir.iterdir()) and "torrents" in src_dir.parts:
            src_dir.rmdir()
    except OSError:
        pass

    return dest_file

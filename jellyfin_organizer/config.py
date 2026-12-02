"""Configuration loader for Jellyfin Auto Organizer."""

from dataclasses import dataclass
import os
from pathlib import Path


def _load_dotenv(dotenv_path: Path) -> None:
    """Load key=value pairs from a .env file into os.environ if not already set."""
    if not dotenv_path.is_file():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class Config:
    """Runtime configuration for connecting to Jellyfin."""

    jellyfin_url: str
    api_key: str
    user_id: str
    subtitle_languages: tuple[str, ...]
    recent_days: int
    smb_root: str
    server_media_prefix: str
    tv_subpath: str

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> "Config":
        """Build configuration from .env file and environment variables."""
        target_env = env_file or (Path.cwd() / ".env")
        _load_dotenv(target_env)

        url = os.environ.get("JELLYFIN_URL", "").rstrip("/")
        api_key = os.environ.get("JELLYFIN_API_KEY", "")
        user_id = os.environ.get("JELLYFIN_USER_ID", "")
        langs_raw = os.environ.get("SUBTITLE_LANGUAGES", "por,pob")
        recent_days = int(os.environ.get("RECENT_DAYS", "30"))
        smb_root = os.environ.get("SMB_ROOT", r"\\pennerserver2\WD_2TB")
        server_media_prefix = os.environ.get("SERVER_MEDIA_PREFIX", "/WD_2TB_01_FilmesESeries")
        tv_subpath = os.environ.get("TV_SUBPATH", "media/tv")

        missing = [
            name
            for name, val in (
                ("JELLYFIN_URL", url),
                ("JELLYFIN_API_KEY", api_key),
                ("JELLYFIN_USER_ID", user_id),
            )
            if not val
        ]
        if missing:
            raise ValueError(
                f"Missing required configuration variables: {', '.join(missing)}"
            )

        langs = tuple(lang.strip().lower() for lang in langs_raw.split(",") if lang.strip())
        return cls(
            jellyfin_url=url,
            api_key=api_key,
            user_id=user_id,
            subtitle_languages=langs or ("por",),
            recent_days=recent_days,
            smb_root=smb_root,
            server_media_prefix=server_media_prefix,
            tv_subpath=tv_subpath,
        )

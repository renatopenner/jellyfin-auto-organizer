"""Smart release-name parser for torrent/download filenames and Jellyfin titles."""

from dataclasses import dataclass
import re

_SITE_PREFIX_RE = re.compile(
    r"^(?:www\.[a-z0-9.-]+\.[a-z]{2,}\s*[-–—]\s*|\[[^\]]+\]\s*)+",
    re.IGNORECASE,
)

_EPISODE_RE = re.compile(
    r"(?:^|[.\s_-])[ST]?(\d{1,2})[Ex](\d{1,2})(?:-\d{1,2})*(?:$|[.\s_-])",
    re.IGNORECASE,
)

_YEAR_RE = re.compile(r"\b((?:19|20)\d{2})\b")

_NOISE_RE = re.compile(
    r"\b(?:"
    r"2160p|1080p|720p|480p|4k|uhd|fhd|hd|sd|"
    r"web-?dl|webrip|bluray|bdrip|brrip|dvdrip|hdrip|hdtv|remux|proper|repack|"
    r"dual|dublado|legendado|nacional|pt-?br|"
    r"ddp?\s*5\.?1|atmos|truehd|dts(?:-hd)?|aac|ac3|eac3|mp3|"
    r"dovi|dolby|vision|hdr10\+?|sdr|10bit|8bit|"
    r"x264|x265|h\.?264|h\.?265|hevc|av1|xvid|"
    r"yify|yts(?:\.mx)?|rarbg|bludv|wolverdon(?:filmes)?(?:\.com)?|sm737|comando|"
    r"extended|uncut|directors\.?cut|versao\.?estendida"
    r")\b",
    re.IGNORECASE,
)

_EXT_RE = re.compile(r"\.(?:mkv|mp4|avi|mov|m4v|wmv|ts)$", re.IGNORECASE)

RAW_RELEASE_PATTERN = re.compile(
    r"(?:1080p|720p|2160p|web-?dl|bluray|x264|x265|bludv|wolverdon|uindex|\.(?:mkv|mp4|avi)$)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedMedia:
    """Structured metadata extracted from a raw media title or filename."""

    kind: str  # "movie" or "episode"
    title: str
    year: int | None = None
    season: int | None = None
    episode: int | None = None


def is_raw_release_name(name: str) -> bool:
    """Return True if a Jellyfin item name looks like an unparsed release filename."""
    return bool(RAW_RELEASE_PATTERN.search(name or ""))


def parse_media_name(raw_name: str) -> ParsedMedia:
    """Extract clean title, year, and season/episode numbers from a raw name."""
    cleaned = _EXT_RE.sub("", raw_name.strip())
    cleaned = _SITE_PREFIX_RE.sub("", cleaned)
    cleaned = cleaned.replace(".", " ").replace("_", " ")

    ep_match = _EPISODE_RE.search(cleaned)
    if ep_match:
        season = int(ep_match.group(1))
        episode = int(ep_match.group(2))
        title_part = cleaned[: ep_match.start()].strip(" -–—[]()")
        title_part = _NOISE_RE.sub(" ", title_part)
        title = re.sub(r"\s{2,}", " ", title_part).strip(" -–—[]()")
        return ParsedMedia(kind="episode", title=title, season=season, episode=episode)

    year: int | None = None
    year_match = _YEAR_RE.search(cleaned)
    if year_match:
        year = int(year_match.group(1))
        title_part = cleaned[: year_match.start()]
    else:
        noise_match = _NOISE_RE.search(cleaned)
        title_part = cleaned[: noise_match.start()] if noise_match else cleaned

    title_part = _NOISE_RE.sub(" ", title_part)
    title = re.sub(r"[\[\]()]+", " ", title_part)
    title = re.sub(r"\s{2,}", " ", title).strip(" -–—")
    return ParsedMedia(kind="movie", title=title or raw_name.strip(), year=year)

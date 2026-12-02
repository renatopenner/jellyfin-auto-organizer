"""Core automation pipeline for Jellyfin metadata, posters, categorization, and subtitles."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import logging
from typing import Any
from urllib import request

from .ad_cleaner import is_ad_video
from .client import JellyfinAPIError, JellyfinClient
from .config import Config
from .media_router import move_episode_to_tv_library
from .parser import ParsedMedia, is_raw_release_name, parse_media_name

logger = logging.getLogger(__name__)


@dataclass
class OrganizerReport:
    """Summary of actions taken (or planned in dry-run) during an organizer run."""

    scanned_items: int = 0
    ads_deleted: list[str] = field(default_factory=list)
    episodes_routed: list[str] = field(default_factory=list)
    movies_fixed: list[str] = field(default_factory=list)
    episodes_fixed: list[str] = field(default_factory=list)
    series_fixed: list[str] = field(default_factory=list)
    subtitles_downloaded: list[str] = field(default_factory=list)
    collections_refreshed: bool = False
    warnings: list[str] = field(default_factory=list)


def _download_bytes(url: str, timeout: int = 20) -> bytes:
    req = request.Request(url=url, headers={"User-Agent": "JellyfinAutoOrganizer/1.0"})
    with request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def _needs_metadata_fix(item: dict[str, Any]) -> bool:
    """Return True when an item lacks synopsis, provider IDs, primary image, or has a raw name."""
    if item.get("LockData"):
        return False
    has_overview = bool(item.get("Overview"))
    has_providers = bool(item.get("ProviderIds"))
    has_primary = bool((item.get("ImageTags") or {}).get("Primary"))
    raw_name = is_raw_release_name(item.get("Name", ""))
    return not (has_overview and has_providers and has_primary) or raw_name


def _has_subtitle_language(item: dict[str, Any], languages: tuple[str, ...]) -> bool:
    """Check if an item already has a subtitle stream matching preferred languages."""
    for stream in item.get("MediaStreams") or []:
        if stream.get("Type") != "Subtitle":
            continue
        lang = (stream.get("Language") or "").lower()
        if any(lang.startswith(target[:2]) for target in languages):
            return True
    return False


def _is_recent(item: dict[str, Any], cutoff: datetime | None) -> bool:
    if cutoff is None:
        return True
    raw_date = item.get("DateCreated")
    if not raw_date:
        return True
    try:
        created = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
        return created >= cutoff
    except ValueError:
        return True


class JellyfinOrganizer:
    """Coordinates metadata matching, poster fetching, subtitle downloading, and box-set grouping."""

    def __init__(self, client: JellyfinClient, config: Config, dry_run: bool = False) -> None:
        self.client = client
        self.config = config
        self.dry_run = dry_run

    def run(
        self,
        fix_metadata: bool = True,
        fix_subtitles: bool = True,
        clean_ads: bool = True,
        recent_only: bool = True,
    ) -> OrganizerReport:
        """Execute the requested organization passes."""
        report = OrganizerReport()
        cutoff = (
            datetime.now(timezone.utc) - timedelta(days=self.config.recent_days)
            if recent_only
            else None
        )

        if clean_ads:
            self._clean_ad_videos(report)

        if fix_metadata:
            self._process_movies_and_series(report, cutoff)

        if fix_subtitles:
            self._process_subtitles(report, cutoff)

        if (report.movies_fixed or report.series_fixed) and not self.dry_run:
            self._trigger_task_by_key("TMDbBoxSetsRefreshLibraryTask", report)
            report.collections_refreshed = True

        if report.episodes_routed and not self.dry_run:
            self._trigger_task_by_key("RefreshLibrary", report)

        return report

    def _clean_ad_videos(self, report: OrganizerReport) -> None:
        """Find and delete torrent-site promo/ad clips (e.g. BLUDV.mp4)."""
        items = self.client.get_items(include_types="Movie,Episode")
        for item in items:
            if not is_ad_video(item):
                continue
            item_id = item["Id"]
            path = item.get("Path") or item.get("Name") or item_id
            logger.info("Ad video detected: %s", path)
            if self.dry_run:
                report.ads_deleted.append(f"[DRY-RUN] {path}")
                continue
            try:
                self.client.delete_item(item_id)
                report.ads_deleted.append(path)
            except JellyfinAPIError as exc:
                report.warnings.append(f"Failed to delete ad video '{path}': {exc}")

    def _process_movies_and_series(
        self, report: OrganizerReport, cutoff: datetime | None
    ) -> None:
        items = self.client.get_items(include_types="Movie,Series")
        for item in items:
            if not _is_recent(item, cutoff) and not _needs_metadata_fix(item):
                continue
            report.scanned_items += 1
            if not _needs_metadata_fix(item):
                continue

            item_type = item.get("Type")
            name = item.get("Name", "")
            parsed = parse_media_name(name)

            if item_type == "Movie" and parsed.kind == "episode":
                self._fix_misclassified_episode(item, parsed, report)
            elif item_type == "Movie":
                self._fix_movie(item, parsed, report)
            elif item_type == "Series":
                self._fix_series(item, parsed, report)

    def _fix_movie(
        self, item: dict[str, Any], parsed: ParsedMedia, report: OrganizerReport
    ) -> None:
        item_id = item["Id"]
        results = self.client.remote_search_movie(parsed.title, parsed.year)
        if not results:
            report.warnings.append(f"No movie match found for '{item.get('Name')}' ({parsed.title})")
            return

        best = results[0]
        provider_ids = best.get("ProviderIds") or {}
        matched_name = best.get("Name") or parsed.title
        matched_year = best.get("ProductionYear") or parsed.year

        logger.info("Movie match: '%s' -> '%s' (%s)", item.get("Name"), matched_name, matched_year)
        if self.dry_run:
            report.movies_fixed.append(f"[DRY-RUN] {item.get('Name')} -> {matched_name}")
            return

        dto = self.client.get_item(item_id)
        dto["Name"] = matched_name
        if matched_year:
            dto["ProductionYear"] = matched_year
        if provider_ids:
            dto["ProviderIds"] = provider_ids
        self.client.update_item(item_id, dto)
        self.client.refresh_item(item_id, replace_images=True)
        report.movies_fixed.append(f"{matched_name} ({matched_year or '?'})")

    def _fix_misclassified_episode(
        self, item: dict[str, Any], parsed: ParsedMedia, report: OrganizerReport
    ) -> None:
        """Fix TV episodes that landed inside a Movies library (e.g., torrents folder)."""
        item_id = item["Id"]
        results = self.client.remote_search_series(parsed.title)
        if not results:
            report.warnings.append(
                f"No series match found for misclassified episode '{item.get('Name')}'"
            )
            return

        best = results[0]
        series_name = best.get("Name") or parsed.title
        server_path = item.get("Path") or ""

        routed_dest = move_episode_to_tv_library(
            server_path=server_path,
            series_name=series_name,
            parsed=parsed,
            server_prefix=self.config.server_media_prefix,
            smb_root=self.config.smb_root,
            tv_subpath=self.config.tv_subpath,
            dry_run=self.dry_run,
        )
        if routed_dest is not None:
            prefix = "[DRY-RUN] " if self.dry_run else ""
            logger.info("Routed episode to Séries: %s -> %s", item.get("Name"), routed_dest)
            report.episodes_routed.append(f"{prefix}{item.get('Name')} -> {routed_dest}")
            return

        ep_tag = f"T{parsed.season:02d}E{parsed.episode:02d}"
        formatted_name = f"{series_name} ({ep_tag})"
        overview = best.get("Overview") or f"{series_name} — Temporada {parsed.season}, Episódio {parsed.episode}."
        image_url = best.get("ImageUrl")

        logger.info("Misclassified episode: '%s' -> '%s'", item.get("Name"), formatted_name)
        report.warnings.append(
            f"'{item.get('Name')}' está na biblioteca Filmes ({server_path}); "
            "não foi possível acessar o compartilhamento SMB para mover para Séries."
        )
        if self.dry_run:
            report.episodes_fixed.append(f"[DRY-RUN] {item.get('Name')} -> {formatted_name}")
            return

        dto = self.client.get_item(item_id)
        dto["Name"] = formatted_name
        dto["OriginalTitle"] = parsed.title
        dto["ForcedSortName"] = f"{parsed.title} {parsed.season:02d} {parsed.episode:02d}"
        if best.get("ProductionYear"):
            dto["ProductionYear"] = best["ProductionYear"]
        dto["Overview"] = overview
        dto["LockData"] = True
        self.client.update_item(item_id, dto)

        if image_url:
            try:
                img_bytes = _download_bytes(image_url)
                self.client.upload_image(item_id, img_bytes, image_type="Primary")
            except Exception as exc:  # noqa: BLE001
                report.warnings.append(f"Failed to upload poster for {formatted_name}: {exc}")

        report.episodes_fixed.append(formatted_name)

    def _fix_series(
        self, item: dict[str, Any], parsed: ParsedMedia, report: OrganizerReport
    ) -> None:
        item_id = item["Id"]
        results = self.client.remote_search_series(parsed.title, parsed.year)
        if not results:
            report.warnings.append(f"No series match found for '{item.get('Name')}'")
            return

        best = results[0]
        matched_name = best.get("Name") or parsed.title
        if self.dry_run:
            report.series_fixed.append(f"[DRY-RUN] {item.get('Name')} -> {matched_name}")
            return

        dto = self.client.get_item(item_id)
        dto["Name"] = matched_name
        if best.get("ProviderIds"):
            dto["ProviderIds"] = best["ProviderIds"]
        self.client.update_item(item_id, dto)
        self.client.refresh_item(item_id, replace_images=True)
        report.series_fixed.append(matched_name)

    def _process_subtitles(
        self, report: OrganizerReport, cutoff: datetime | None
    ) -> None:
        items = self.client.get_items(include_types="Movie,Episode", limit=250)
        for item in items:
            if not _is_recent(item, cutoff):
                continue
            if _has_subtitle_language(item, self.config.subtitle_languages):
                continue

            item_id = item["Id"]
            name = item.get("Name", item_id)
            downloaded = False
            for lang in self.config.subtitle_languages:
                try:
                    subs = self.client.search_subtitles(item_id, lang)
                except JellyfinAPIError as exc:
                    report.warnings.append(f"Subtitle search failed for '{name}' ({lang}): {exc}")
                    continue

                if not subs:
                    continue

                best_sub = next((s for s in subs if s.get("Format") == "srt"), subs[0])
                sub_id = best_sub.get("Id")
                if not sub_id:
                    continue

                if self.dry_run:
                    report.subtitles_downloaded.append(
                        f"[DRY-RUN] {name} ({lang}: {best_sub.get('Name', sub_id)})"
                    )
                    downloaded = True
                    break

                try:
                    self.client.download_subtitle(item_id, sub_id)
                    report.subtitles_downloaded.append(f"{name} ({lang})")
                    downloaded = True
                    break
                except JellyfinAPIError as exc:
                    report.warnings.append(f"Subtitle download failed for '{name}': {exc}")

            if not downloaded:
                logger.debug("No matching subtitle found for '%s'", name)

    def _trigger_task_by_key(self, task_key: str, report: OrganizerReport) -> None:
        try:
            tasks = self.client.get_scheduled_tasks()
            target_task = next(
                (t for t in tasks if t.get("Key") == task_key),
                None,
            )
            if target_task and target_task.get("State") == "Idle":
                self.client.run_scheduled_task(target_task["Id"])
        except JellyfinAPIError as exc:
            report.warnings.append(f"Failed to trigger task {task_key}: {exc}")

"""Lightweight Jellyfin REST API client using Python standard library."""

import base64
import json
from typing import Any
from urllib import error, parse, request


class JellyfinAPIError(RuntimeError):
    """Raised when a Jellyfin API request fails."""


class JellyfinClient:
    """HTTP client for Jellyfin Server REST API."""

    def __init__(self, base_url: str, api_key: str, user_id: str, timeout: int = 30) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.user_id = user_id
        self.timeout = timeout

    def _headers(self, content_type: str | None = "application/json; charset=utf-8") -> dict[str, str]:
        headers = {
            "Authorization": f'MediaBrowser Token="{self.api_key}"',
            "Accept": "application/json",
        }
        if content_type:
            headers["Content-Type"] = content_type
        return headers

    def _request(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None = None,
        json_body: Any = None,
        raw_body: bytes | None = None,
        content_type: str | None = "application/json; charset=utf-8",
    ) -> Any:
        url = f"{self.base_url}{path}"
        if params:
            filtered = {k: v for k, v in params.items() if v is not None}
            if filtered:
                url = f"{url}?{parse.urlencode(filtered)}"

        data = raw_body
        if json_body is not None:
            data = json.dumps(json_body, ensure_ascii=False).encode("utf-8")

        req = request.Request(
            url=url,
            data=data,
            headers=self._headers(content_type=content_type if data is not None else None),
            method=method,
        )
        try:
            with request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read()
                if not raw:
                    return None
                return json.loads(raw.decode("utf-8"))
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise JellyfinAPIError(f"{method} {path} -> HTTP {exc.code}: {detail}") from exc
        except error.URLError as exc:
            raise JellyfinAPIError(f"{method} {path} -> URL error: {exc.reason}") from exc

    def get_items(
        self,
        include_types: str = "Movie,Series",
        fields: str = "Path,Overview,ProviderIds,DateCreated,MediaStreams,Genres,LockData",
        sort_by: str = "DateCreated",
        sort_order: str = "Descending",
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        """Query library items for the configured user."""
        data = self._request(
            "GET",
            f"/Users/{self.user_id}/Items",
            params={
                "IncludeItemTypes": include_types,
                "Recursive": "true",
                "Fields": fields,
                "SortBy": sort_by,
                "SortOrder": sort_order,
                "Limit": limit,
            },
        )
        return data.get("Items", []) if data else []

    def get_item(self, item_id: str) -> dict[str, Any]:
        """Fetch full item DTO required for updates."""
        return self._request("GET", f"/Users/{self.user_id}/Items/{item_id}")

    def update_item(self, item_id: str, item_dto: dict[str, Any]) -> None:
        """Persist modified item metadata."""
        self._request("POST", f"/Items/{item_id}", json_body=item_dto)

    def refresh_item(self, item_id: str, replace_images: bool = True) -> None:
        """Trigger full metadata and image refresh on Jellyfin."""
        self._request(
            "POST",
            f"/Items/{item_id}/Refresh",
            params={
                "MetadataRefreshMode": "FullRefresh",
                "ImageRefreshMode": "FullRefresh" if replace_images else "Default",
                "ReplaceAllMetadata": "true",
                "ReplaceAllImages": "true" if replace_images else "false",
            },
        )

    def remote_search_movie(self, name: str, year: int | None = None) -> list[dict[str, Any]]:
        """Search configured movie metadata providers via Jellyfin."""
        search_info: dict[str, Any] = {"Name": name}
        if year:
            search_info["Year"] = year
        return (
            self._request(
                "POST",
                "/Items/RemoteSearch/Movie",
                json_body={"SearchInfo": search_info, "IncludeDisabledProviders": False},
            )
            or []
        )

    def remote_search_series(self, name: str, year: int | None = None) -> list[dict[str, Any]]:
        """Search configured TV series metadata providers via Jellyfin."""
        search_info: dict[str, Any] = {"Name": name}
        if year:
            search_info["Year"] = year
        return (
            self._request(
                "POST",
                "/Items/RemoteSearch/Series",
                json_body={"SearchInfo": search_info, "IncludeDisabledProviders": False},
            )
            or []
        )

    def upload_image(
        self,
        item_id: str,
        image_bytes: bytes,
        image_type: str = "Primary",
        content_type: str = "image/jpeg",
    ) -> None:
        """Upload a base64-encoded image to a Jellyfin item."""
        b64_payload = base64.b64encode(image_bytes)
        self._request(
            "POST",
            f"/Items/{item_id}/Images/{image_type}",
            raw_body=b64_payload,
            content_type=content_type,
        )

    def search_subtitles(self, item_id: str, language: str) -> list[dict[str, Any]]:
        """Search subtitles for an item using configured subtitle providers."""
        return self._request("GET", f"/Items/{item_id}/RemoteSearch/Subtitles/{language}") or []

    def download_subtitle(self, item_id: str, subtitle_id: str) -> None:
        """Download a subtitle by provider subtitle ID into Jellyfin."""
        self._request("POST", f"/Items/{item_id}/RemoteSearch/Subtitles/{subtitle_id}")

    def get_scheduled_tasks(self) -> list[dict[str, Any]]:
        """List server scheduled tasks."""
        return self._request("GET", "/ScheduledTasks") or []

    def run_scheduled_task(self, task_id: str) -> None:
        """Trigger a Jellyfin scheduled task by ID."""
        self._request("POST", f"/ScheduledTasks/Running/{task_id}")

    def delete_item(self, item_id: str) -> None:
        """Delete an item (and its media file if permitted) from Jellyfin."""
        self._request("DELETE", f"/Items/{item_id}")

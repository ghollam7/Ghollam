"""Refresh a static YouTube Data API feed without exposing its key to visitors."""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

API_ROOT = "https://www.googleapis.com/youtube/v3"
API_KEY = os.environ.get("YOUTUBE_API_KEY", "").strip()
HANDLE = os.environ.get("YOUTUBE_HANDLE", "@real15-madrid").strip()
SHORTS_PLAYLIST_ID = os.environ.get("YOUTUBE_SHORTS_PLAYLIST_ID", "").strip()
OUTPUT = Path(os.environ.get("YOUTUBE_FEED_OUTPUT", "outputs/data/youtube-feed.json"))


class FeedError(Exception):
    """A safe-to-print API or feed error with no secret-bearing URL."""


def api_get(resource: str, **params: str | int) -> dict:
    query = urlencode(params)
    request = Request(
        f"{API_ROOT}/{resource}?{query}",
        headers={"x-goog-api-key": API_KEY, "Accept": "application/json"},
    )
    last_error = "request failed"
    for attempt in range(3):
        try:
            with urlopen(request, timeout=25) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(payload, dict):
                raise FeedError(f"Unexpected YouTube response from {resource}.")
            return payload
        except HTTPError as error:
            last_error = f"HTTP {error.code} from {resource}"
            if error.code < 500 and error.code != 429:
                break
        except (URLError, TimeoutError, json.JSONDecodeError) as error:
            last_error = f"Network or JSON error from {resource} ({type(error).__name__})"
        if attempt < 2:
            time.sleep(1 + attempt)
    raise FeedError(last_error)


def best_thumbnail(snippet: dict) -> str:
    thumbnails = snippet.get("thumbnails") or {}
    for size in ("maxres", "standard", "high", "medium", "default"):
        url = (thumbnails.get(size) or {}).get("url", "")
        if url.startswith("https://"):
            return url
    return ""


def playlist_videos(playlist_id: str, limit: int = 12) -> list[dict]:
    response = api_get(
        "playlistItems",
        part="snippet,contentDetails",
        playlistId=playlist_id,
        maxResults=limit,
    )
    result: list[dict] = []
    for item in response.get("items", []):
        snippet = item.get("snippet") or {}
        details = item.get("contentDetails") or {}
        resource = snippet.get("resourceId") or {}
        video_id = details.get("videoId") or resource.get("videoId")
        title = (snippet.get("title") or "").strip()
        if not video_id or not title or title.casefold() in {"deleted video", "private video"}:
            continue
        result.append({
            "id": video_id,
            "title": title,
            "publishedAt": details.get("videoPublishedAt") or snippet.get("publishedAt"),
            "thumbnailUrl": best_thumbnail(snippet),
        })
        if len(result) >= limit:
            break
    return result


def load_previous() -> dict:
    try:
        value = json.loads(OUTPUT.read_text(encoding="utf-8-sig"))
        return value if isinstance(value, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def write_atomically(data: dict) -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(prefix="youtube-feed-", suffix=".tmp", dir=OUTPUT.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        os.replace(temp_name, OUTPUT)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


def main() -> int:
    if not API_KEY:
        raise FeedError("Missing YOUTUBE_API_KEY environment secret.")
    if not HANDLE:
        raise FeedError("Missing YOUTUBE_HANDLE configuration.")

    previous = load_previous()
    channel_response = api_get("channels", part="contentDetails,snippet", forHandle=HANDLE, maxResults=1)
    channels = channel_response.get("items") or []
    if not channels:
        raise FeedError(f"No YouTube channel found for handle {HANDLE}.")
    channel = channels[0]
    uploads_playlist = ((channel.get("contentDetails") or {}).get("relatedPlaylists") or {}).get("uploads")
    if not uploads_playlist:
        raise FeedError("YouTube did not return the channel uploads playlist.")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    shorts: list[dict] = []
    shorts_updated_at = previous.get("shortsUpdatedAt")
    if SHORTS_PLAYLIST_ID:
        try:
            shorts = playlist_videos(SHORTS_PLAYLIST_ID, limit=8)
            shorts_updated_at = now
            shorts_status = "ok"
        except FeedError as error:
            # Preserve the last good Shorts snapshot if the optional feed is temporarily unavailable.
            shorts = previous.get("shorts") if isinstance(previous.get("shorts"), list) else []
            shorts_status = "stale" if shorts else "unavailable"
            print(f"Shorts refresh skipped; keeping previous data ({error}).", file=sys.stderr)
    else:
        shorts_status = "unconfigured"

    # The API has no dedicated Shorts flag. Exclude IDs in the curated Shorts playlist
    # so the same uploads are not duplicated in both sections.
    shorts_ids = {item.get("id") for item in shorts}
    uploaded = playlist_videos(uploads_playlist, limit=50)
    videos = [item for item in uploaded if item.get("id") not in shorts_ids][:12]

    data = {
        "channel": {
            "handle": HANDLE if HANDLE.startswith("@") else f"@{HANDLE}",
            "name": (channel.get("snippet") or {}).get("title") or "RealTalk Madrid",
            "url": "https://www.youtube.com/@real15-madrid",
            "id": channel.get("id"),
        },
        "videos": videos,
        "shorts": shorts,
        "updatedAt": now,
        "shortsUpdatedAt": shorts_updated_at,
        "shortsStatus": shorts_status,
    }
    write_atomically(data)
    print(f"Feed refreshed: {len(videos)} videos, {len(shorts)} Shorts.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except FeedError as error:
        print(f"YouTube feed was not updated: {error}", file=sys.stderr)
        raise SystemExit(1)
